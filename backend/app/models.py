from sqlalchemy import BigInteger, Column, Integer, Float, String, Boolean, ForeignKey, DateTime, JSON, Text
from sqlalchemy.orm import relationship
from .database import Base
import datetime
import secrets
from .clock import utcnow

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_admin = Column(Boolean, default=False)
    seat_id = Column(String, nullable=True) # Mapping Poste 2D
    team_name = Column(String, nullable=True) # Nom d'équipe
    team_joined_at = Column(DateTime, nullable=True) # When team_name last changed: team chat history starts there
    # Random for each new account (SQLite can give a deleted account's id and name to a new one,
    # and a session must not open it); bumped on password reset so older sessions stop working
    token_version = Column(Integer, default=lambda: secrets.randbelow(2**31 - 1) + 1)
    ia_blocked = Column(Boolean, default=False) # Admin can block user from AI chat
    points = Column(Float, default=0) # Accumulated tournament points
    avatar_url = Column(String, nullable=True) # URL / path of user avatar
    avatar_shape = Column(String, default="circle") # Display shape: circle, rounded, square
    last_active_at = Column(DateTime, nullable=True)
    public_chat_muted_until = Column(DateTime, nullable=True) # Mute public chat
    public_chat_mute_minutes = Column(Integer, nullable=True) # its length, so the admin sees which button was used
    ia_blocked_at = Column(DateTime, nullable=True)   # last block from the assistant
    ia_unblocked_at = Column(DateTime, nullable=True) # when an administrator lifted it
    
    def mute_public_chat(self, minutes):
        """Silences the player in the public chat for `minutes` from now; 0 or None lifts it."""
        if minutes and minutes > 0:
            self.public_chat_muted_until = utcnow() + datetime.timedelta(minutes=minutes)
            self.public_chat_mute_minutes = int(minutes)
        else:
            self.public_chat_muted_until = None
            self.public_chat_mute_minutes = None

    @property
    def public_chat_mute(self) -> dict:
        """The running mute for the pages: its end in UTC (with the "Z" a browser needs) and its length."""
        until = self.public_chat_muted_until
        if not until or until <= utcnow():
            return {"public_chat_muted_until": None, "public_chat_mute_minutes": None}
        return {"public_chat_muted_until": until.isoformat() + "Z", "public_chat_mute_minutes": self.public_chat_mute_minutes}

    @property
    def is_online(self) -> bool:
        from .websockets import manager as ws_manager
        if ws_manager.is_user_online(self.id):
            return True
        from .database import ACTIVE_USERS
        last_active = ACTIVE_USERS.get(self.id)
        if not last_active:
            return False
        import datetime
        return (utcnow() - last_active).total_seconds() < 120
    
    tournaments = relationship("TournamentParticipant", back_populates="user")


class Game(Base):
    __tablename__ = "games"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    image_url = Column(String, nullable=True)
    rules = Column(Text, nullable=True)
    default_config = Column(JSON, nullable=True) # e.g. team_size, bracket_type
    lancommander_id = Column(String, nullable=True) # same game on the linked LANCommander server
    # Its LANCommander game servers: given to ready matches without waiting for an organiser, and what each is told
    lancommander_auto_server = Column(Boolean, default=False)
    lancommander_commands = Column(Text, nullable=True)
    # How its servers print a match's result (match_score_reader.READERS), or None
    lancommander_score_reader = Column(String, nullable=True)
    
    tournaments = relationship("Tournament", back_populates="game", cascade="all, delete-orphan")

class Tournament(Base):
    __tablename__ = "tournaments"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    status = Column(String, default="OPEN", index=True) # OPEN, RUNNING, DONE, CLOSED
    game_id = Column(Integer, ForeignKey("games.id", ondelete="CASCADE"), nullable=True, index=True)
    config = Column(JSON, nullable=True) # Settings: bracket_type, use_teams, pts_*, etc.
    bracket = Column(JSON, nullable=True) # Match data after start
    results = Column(JSON, nullable=True) # Final standings + points distributed at close
    points_per_win = Column(Integer, default=3)
    # Hidden from players (admins still see it): paused, being prepared, or cancelled
    is_hidden = Column(Boolean, default=False)
    
    game = relationship("Game", back_populates="tournaments")
    participants = relationship("TournamentParticipant", back_populates="tournament", cascade="all, delete-orphan")
    teams = relationship("TournamentTeam", back_populates="tournament", cascade="all, delete-orphan")
    match_reports = relationship("MatchReport", cascade="all, delete-orphan")
    conflicts = relationship("Conflict", cascade="all, delete-orphan")


class TournamentParticipant(Base):
    __tablename__ = "tournament_participants"
    id = Column(Integer, primary_key=True, index=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    team_name = Column(String, nullable=True)
    
    tournament = relationship("Tournament", back_populates="participants")
    user = relationship("User", back_populates="tournaments")

class TournamentTeam(Base):
    __tablename__ = "tournament_teams"
    id = Column(Integer, primary_key=True, index=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True)
    name = Column(String)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    captain_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    is_locked = Column(Boolean, default=False)
    
    tournament = relationship("Tournament", back_populates="teams")
    members = relationship("TournamentTeamMember", back_populates="team", cascade="all, delete-orphan")

class TournamentTeamMember(Base):
    __tablename__ = "tournament_team_members"
    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("tournament_teams.id", ondelete="CASCADE"), index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    
    team = relationship("TournamentTeam", back_populates="members")

class KnowledgeBase(Base):
    __tablename__ = "knowledge_base"
    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text)
    metadata_json = Column(JSON) # e.g. game_id, category
    # Embedding stored as JSON-serialized list of floats (searched via numpy in memory)
    embedding_json = Column(Text, nullable=True)
    # Model that produced embedding_json: entries indexed by another model are re-indexed, not compared
    embed_model = Column(String, nullable=True)

class RoomMap(Base):
    __tablename__ = "room_map"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, default="Main Room")
    layout = Column(JSON) # SVG coordinates, background image URL, etc.

class MatchReport(Base):
    __tablename__ = "match_reports"
    id = Column(Integer, primary_key=True, index=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True)
    match_s = Column(Integer) # Bracket section
    match_r = Column(Integer) # Round
    match_m = Column(Integer) # Match index
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    score = Column(JSON) # [score_p1, score_p2]
    timestamp = Column(DateTime, default=utcnow)

class Conflict(Base):
    __tablename__ = "conflicts"
    id = Column(Integer, primary_key=True, index=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), index=True)
    match_id_str = Column(String) # e.g. "WB R1 M1"
    resolved = Column(Boolean, default=False)
    admin_notes = Column(Text, nullable=True)

class SystemConfig(Base):
    __tablename__ = "system_config"
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True)
    value = Column(JSON) # Store any structured config

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title = Column(String, default="Nouvelle conversation")
    model = Column(String, nullable=True) # Specific model for this conversation
    summary = Column(Text, nullable=True) # Intelligent context persistence
    
    compressed_context = Column(Text, nullable=True)
    compressed_at = Column(DateTime, nullable=True)
    compression_mode = Column(String, nullable=True)
    auto_compression_mode = Column(String, nullable=True)
    admin_override = Column(Boolean, default=False)  # When True, admin controls responses
    admin_last_read_message_id = Column(Integer, default=0)
    player_last_read_message_id = Column(Integer, default=0)
    title_generation_attempted = Column(Boolean, default=False, server_default="0")

    created_at = Column(DateTime, default=utcnow, index=True)
    
    messages = relationship("ChatMessage", back_populates="conversation", cascade="all, delete-orphan")

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    role = Column(String) # user, bot
    content = Column(Text)
    image_path = Column(String, nullable=True)  # Relative path to attached image
    timestamp = Column(DateTime, default=utcnow, index=True)
    meta = Column(JSON, nullable=True)
    
    conversation = relationship("Conversation", back_populates="messages")

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type = Column(String)  # "tournament_closed", "admin_message", "system", etc.
    category = Column(String, nullable=True, index=True)  # "match_ready", "admin_message", "announcement", etc.
    title = Column(String)
    content = Column(Text)
    link = Column(String, nullable=True)  # "/dashboard/tournaments/1", "/dashboard/players?chat=5", etc.
    is_read = Column(Boolean, default=False, index=True)
    # Archived: hidden from the notification list without being deleted (deleted from the archive view)
    is_archived = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    metadata_json = Column(JSON, nullable=True)  # tournament_id, conversation_id, etc.


class Device(Base):
    """Jeton d'appareil persistant pour l'écoute des notifications d'arrière-plan."""
    __tablename__ = "devices"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token = Column(String, unique=True, index=True)  # Jeton "dev_..." persistant
    platform = Column(String)  # "android", "ios", "web"
    name = Column(String, nullable=True)  # "Pixel 8", "iPhone 13"
    push_token = Column(String, nullable=True)  # Pour relais FCM / APNs futur
    device_key = Column(String, nullable=True)  # Clé de chiffrement client
    created_at = Column(DateTime, default=utcnow)
    last_seen = Column(DateTime, default=utcnow)

    user = relationship("User", backref="devices")

class PushSubscription(Base):
    """A browser's Web Push subscription (HTTPS only): notifications reach it with the page closed."""
    __tablename__ = "push_subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint = Column(String, unique=True, index=True)
    p256dh = Column(String)
    auth = Column(String)
    prefs = Column(JSON, nullable=True)  # the device's notification settings (lib/push.ts), checked before sending
    tz_offset = Column(Integer, default=0)  # minutes, as Date.getTimezoneOffset(), for the quiet hours
    failures = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)
    last_success_at = Column(DateTime, nullable=True)

class PrivateMessage(Base):
    __tablename__ = "private_messages"
    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    receiver_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    content = Column(Text)
    image_path = Column(String, nullable=True)
    link_preview = Column(JSON, nullable=True)
    reactions = Column(JSON, nullable=True, default=dict)
    reply_to_id = Column(Integer, ForeignKey("private_messages.id", ondelete="SET NULL"), nullable=True, index=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow, index=True)

    sender = relationship("User", foreign_keys=[sender_id], backref="sent_private_messages")
    receiver = relationship("User", foreign_keys=[receiver_id], backref="received_private_messages")
    reply_to = relationship("PrivateMessage", remote_side=[id], foreign_keys=[reply_to_id])

class GroupChannel(Base):
    """Canal de groupe (team-only ou inter-team). AXE-12."""
    __tablename__ = "group_channels"
    id = Column(Integer, primary_key=True, index=True)
    channel_key = Column(String, unique=True, index=True)  # "team:Alpha Wolves" ou "inter:Alpha Wolves|Neon Vipers"
    channel_type = Column(String)  # "team" ou "inter"
    team_names = Column(JSON)  # ["Alpha Wolves"] ou ["Alpha Wolves", "Neon Vipers"]
    created_at = Column(DateTime, default=utcnow)

    messages = relationship("GroupMessage", back_populates="channel", cascade="all, delete-orphan")

class GroupMessage(Base):
    """Message dans un canal de groupe. AXE-12."""
    __tablename__ = "group_messages"
    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("group_channels.id", ondelete="CASCADE"), index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    content = Column(Text)
    image_path = Column(String, nullable=True)
    link_preview = Column(JSON, nullable=True)
    reactions = Column(JSON, nullable=True, default=dict)
    reply_to_id = Column(Integer, ForeignKey("group_messages.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)

    channel = relationship("GroupChannel", back_populates="messages")
    sender = relationship("User", foreign_keys=[sender_id])
    reply_to = relationship("GroupMessage", remote_side=[id], foreign_keys=[reply_to_id])

class GroupMessageRead(Base):
    """Dernier message lu par user dans un channel. AXE-12."""
    __tablename__ = "group_message_reads"
    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("group_channels.id", ondelete="CASCADE"), index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    last_read_message_id = Column(Integer, default=0)

class Award(Base):
    """Prix loufoques et classiques de fin de LAN."""
    __tablename__ = "awards"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    award_key = Column(String, nullable=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", backref="awards")

class AdminCallRequest(Base):
    """Demandes d'escalade vers un admin déclenchées par l'IA ou manuellement."""
    __tablename__ = "admin_call_requests"
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_id  = Column(Integer, ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    reason           = Column(Text)           # Explication concise du problème
    question         = Column(Text)           # Reformulation structurée de la demande non résolue
    source           = Column(String, default="manual")  # "manual" | "ia"
    status           = Column(String, default="pending", index=True)  # pending / resolved / dismissed
    created_at       = Column(DateTime, default=utcnow)
    resolved_at      = Column(DateTime, nullable=True)
    resolved_by      = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolution_note  = Column(Text, nullable=True)

class RagSuggestion(Base):
    """Suggestions de contenu RAG générées par l'IA en cas de lacune de connaissance."""
    __tablename__ = "rag_suggestions"
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    conversation_id  = Column(Integer, ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True, index=True)
    question         = Column(Text)           # Question structurée générée par l'IA
    context          = Column(Text)           # Ce que l'utilisateur a demandé (texte brut)
    category         = Column(String, nullable=True)  # technique / règles / logistique / autre
    similarity_hash  = Column(String, nullable=True, index=True)  # MD5 normalisé pour dédoublonnage
    status           = Column(String, default="pending", index=True)  # pending / approved / rejected
    created_at       = Column(DateTime, default=utcnow)
    approved_at      = Column(DateTime, nullable=True)
    approved_by      = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_content = Column(Text, nullable=True)   # Réponse admin avant injection RAG

class PublicChatMessage(Base):
    """Message du Chat Public avec gestion des médias, mentions et bots."""
    __tablename__ = "public_chat_messages"
    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    sender_name      = Column(String, nullable=True) # Nom d'affichage pour Alanbix ou Système
    is_bot           = Column(Boolean, default=False)
    content          = Column(Text, nullable=False)
    image_path       = Column(String, nullable=True) # Image ou GIF uploadé
    link_preview     = Column(JSON, nullable=True) # { url, title, description, image, site_name }
    mentions         = Column(JSON, nullable=True) # { user_ids: [...], has_alanbix: bool }
    is_deleted       = Column(Boolean, default=False, index=True) # Soft delete pour modération
    reactions        = Column(JSON, nullable=True, default=dict) # {"🔥": [user_id_1, user_id_2]}
    reply_to_id      = Column(Integer, ForeignKey("public_chat_messages.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at       = Column(DateTime, default=utcnow, index=True)

    user             = relationship("User", backref="public_chat_messages")
    reply_to         = relationship("PublicChatMessage", remote_side=[id], foreign_keys=[reply_to_id], backref="replies")


class LanCommanderAccount(Base):
    """A player's account on the linked LANCommander server, opened by Alanbix.
    The password is one Alanbix generated for that server only: it renews the session."""
    __tablename__ = "lancommander_accounts"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lc_user_id = Column(String, index=True)  # the id LANCommander names in its webhooks
    lc_username = Column(String)
    password = Column(String)
    access_token = Column(Text)
    refresh_token = Column(Text)
    expires_at = Column(DateTime, nullable=True)
    # This player's Alanbix Pilote declared the alanbix-pilote:// links on their PC: the "My games" page may
    # offer buttons that open it. Set and cleared by Alanbix Pilote itself.
    pilote_link = Column(Boolean, default=False)
    # The games disk of this player's PC, as Alanbix Pilote last saw it (bytes): the "My PC" bar of "My games"
    disk_total = Column(BigInteger, nullable=True)
    disk_free = Column(BigInteger, nullable=True)
    disk_at = Column(DateTime, nullable=True)


class LanCommanderPcLink(Base):
    """A PC Alanbix Pilote has set up for a player. It keeps a token (only its hash is stored here) and may
    come back without a new code, until its cleaning after the LAN or a long time without use."""
    __tablename__ = "lancommander_pc_links"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=utcnow)
    used_at = Column(DateTime, default=utcnow)


class LanCommanderMatchServer(Base):
    """The LANCommander game server a match is played on, started by Alanbix and stopped once the score is in."""
    __tablename__ = "lancommander_match_servers"
    id = Column(Integer, primary_key=True, index=True)
    # No foreign key: the row must outlive a deleted tournament, for its server to be stopped
    tournament_id = Column(Integer, index=True)
    # The match in the bracket (its id: s, r, m) and who played it then: another match in that place frees the server
    section = Column(Integer)
    round = Column(Integer)
    number = Column(Integer)
    players = Column(String)
    lc_server_id = Column(String, index=True)
    name = Column(String)
    host = Column(String)
    port = Column(Integer)
    label = Column(String)   # the match as the server was told
    status = Column(String)  # starting, running, failed
    detail = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    # The score read on the server once the match ended, waiting for a player or an organiser to accept it
    proposal = Column(JSON, nullable=True)


class LanCommanderCopy(Base):
    """A game's archive as it went through a player's PC with Alanbix Pilote's relay (lancommander_share.py):
    where it came from, and the copy the PC keeps for the others of the LAN."""
    __tablename__ = "lancommander_copies"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lc_game_id = Column(String, index=True)
    via = Column(String, nullable=True)            # 'lan' or 'server': where the last install took it from
    source_user_id = Column(Integer, nullable=True)  # the PC (its player) it came from, over the LAN
    shared = Column(Boolean, default=False)        # the PC keeps a verified copy and offers it
    sha256 = Column(String, nullable=True)         # of that copy, as the relay computed it while receiving it
    size = Column(BigInteger, nullable=True)
    uploads = Column(Integer, default=0)           # how many times it sent its copy to another PC
    dropped = Column(String, default="")           # why the copy went: space, freed, cleaning
    updated_at = Column(DateTime, default=utcnow)


class LanCommanderArchiveHash(Base):
    """SHA-256 of a game's archive on LANCommander, computed once by Alanbix: copies from PCs are checked against it."""
    __tablename__ = "lancommander_archive_hashes"
    lc_game_id = Column(String, primary_key=True)
    archive_id = Column(String)
    sha256 = Column(String)
    size = Column(BigInteger)
    computed_at = Column(DateTime, default=utcnow)


class LanCommanderInstall(Base):
    """Last install outcome LANCommander reported for a player and a game."""
    __tablename__ = "lancommander_installs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lc_game_id = Column(String, index=True)
    status = Column(String)  # installed, failed, removed
    updated_at = Column(DateTime, default=utcnow)
