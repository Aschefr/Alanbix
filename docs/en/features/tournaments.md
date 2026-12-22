# 🏆 The Tournament Engine

Alanbix's tournament engine (`tournament_engine.py`) is the operational core of the LAN party. It autonomously handles bracket generation, player propagation, score management, and global point distribution.

---

## 🧭 Tournament Lifecycle

A tournament goes through four main statuses in the database:

```mermaid
graph LR
    OPEN[OPEN / Registrations] --> RUNNING[RUNNING / Active]
    RUNNING --> CLOSED[CLOSED / Closed]
    RUNNING --> DONE[DONE / Finished]
    DONE --> CLOSED
    CLOSED -.->|Reopen| DONE
```

1. **OPEN**: Registrations are open. Players can register, unregister, or create/join tournament teams. On their first sign-in, players can also sign up from the welcome, at the **My Tournaments** step (after the team and the seat): it lists open tournaments with a **Sign up** button, and is left out when no tournament is open. At the seat step, the plan shows the whole room; it moves with a finger or the mouse and zooms by pinching, with the mouse wheel or with the buttons. Reloading the page keeps the current step.
2. **RUNNING**: The bracket is locked and generated. Matches can be scored. Registrations are closed, and players can no longer create, join, leave or delete a team (an admin still can).
3. **DONE**: All matches are played (or the final round is confirmed in Free For All). Scores can still be corrected, and the tournament waits to be closed.
4. **CLOSED**: Final standings are frozen, general ranking points are distributed to player profiles, and AI summaries are sent.

An administrator can also **hide a tournament** (eye icon, or `Hide from players`): players no longer see it, in the lists or on the Projector, until it is shown again.

---

## 🗂️ The 4 Supported Bracket Formats

### 1. Single Elimination (`single_elim`)
* Classic binary tree.
* **Propagation Rule**: The loser is permanently eliminated. The winner advances to the next round (`round + 1`, match = `ceil(m/2)`).
* In case of an odd or non-power-of-2 number of participants, `BYE` slots are generated in Round 1.

### 2. Double Elimination (`double_elim`)
* Same as single elimination but features a **Winners Bracket (WB)** and a **Losers Bracket (LB)**.
* Any player losing in the Winners Bracket is dropped into the Losers Bracket at an equivalent round.
* **Drop Algorithm (Winners -> Losers)**:
  * Losers from `WB Round 1` go to `LB Round 1`.
  * Losers from `WB Round K (K >= 2)` go to Losers round `LB Round 2*(K-1)`.
* The **Grand Final (GF)** pits the undefeated winner of the Winners Bracket against the surviving winner of the Losers Bracket.
* *Display Note*: The Grand Final round is labeled `🏆 FINAL` with a gold style and increased margin to visually distinguish it. Empty Losers rounds are automatically hidden from the DOM.
* **Projector, "Matches to play" view**: between the brackets and the information page, the Projector lists the ready matches of the running tournaments, that is those whose opponents are all known and whose score is not in yet. Each player is called to one match at a time: in a championship, where every match is known from the start, only their next match is shown. When a match has a server ([LANCommander link](lancommander.md)), its name and address are written on the line, and those matches come first. The view is skipped when no match is to be played, and hidden tournaments are left out.
* **Spectator / Dashboard View**: To prevent horizontal compression on standard resolutions, the Winners Bracket and Losers Bracket are displayed as separate layers, stacked vertically on the Spectator view.

![Double Elimination](../../../screenshots/en/tournament_double_elim.png)

### 3. Championship / Round Robin (`round_robin`)
* No elimination tree. Each participant plays every other participant in turn.
* The system uses the **Circle Method** rotation algorithm to automatically schedule match days (rounds) without scheduling conflicts.
* If the number of participants is odd, a dummy "BYE" participant is inserted in each round.
* **Even groups**: players are shared as evenly as possible without going over the chosen size, and nobody is left alone: 5 players in groups of 4 make a group of 3 and a group of 2. Free For All lobbies follow the same rule.
* With several pools, yours comes first; on a phone the pools are stacked one under the other.
* In a team tournament, the score form shows both team names: you enter your team's score, not a personal one.
* **Spectator Readability**: The format features contrasted cards that stay readable over the cinematic game backgrounds.

![Round Robin](../../../screenshots/en/tournament_round_robin.png)

### 4. Free For All (`ffa`)
* Suitable for racing games (Trackmania, Mario Kart) or multiplayer fighting games (4-player Smash).
* A round consists of a single series of placements.
* Each player enters their own round result (an administrator can enter them all). The administrator then confirms the round and sets how many players advance to the next one.
* **Dashboard**: once their result is entered, the match leaves the "to play" list of "My Matches" and moves to the results, with a clock and the note "waiting for the other players". The pencil reopens the entry to correct it until the next round has started.
* **Tree view**: rounds run from left to right, each lobby (group of players) is linked to the lobbies its players came from; zoom, pan and "Recenter" work like the elimination bracket. The administrator picks how many players qualify **per lobby** for the next round. The next round must keep at least 2 players and drop at least one; to name the winner, use "Finish tournament".
* **Fluid Layout**: The spectator view uses a flexible (`flex-wrap`) and dynamic height (`fit-content`) layout that eliminates any superfluous empty space between rounds.
* **Round Cancellation (Rollback)**: FFA round cancellations are secured by an inline, non-intrusive confirmation modal (avoiding blocking browser `window.confirm` dialogs).

![FFA](../../../screenshots/en/tournament_ffa.png)

---

### Groups, then knockout (option for elimination formats)
When creating the tournament (or editing it before the start), choose **"Groups, then knockout"** with the group size and the number of qualifiers per group. The knockout needs at least 2 qualifiers in all: with a single qualifier per group there must be at least 2 groups, otherwise the tournament start is refused. The number of qualifiers can still be changed with "Edit" until the knockout starts.
1. **Group stage**: every group plays a round robin (3 points for a win, 1 for a draw). Group tables are displayed with the qualifiers highlighted.
2. When every group match is played, the organiser clicks **"Start the knockout"**: qualifiers (group winners first, then runners-up...) are seeded into the elimination bracket, avoiding a repeat of a group match in the first round.
3. The **Groups** tab stays available during the knockout; **"Back to the groups"** removes the bracket as long as no knockout match has been played.
Players out after the groups rank behind the knockout players. Once the tournament has started, the format and the game mode are locked (reset the tournament to change them).

![Group stage](../../../screenshots/en/tournament_groups.png)

## ⚙️ Match & Score Mechanics

### A tournament's page (on a computer)
At the top, a header illustrated with the game's picture gives the tournament's name, its state, the game and the format; for a player with a match to play, the quick entry of their score comes just under it, then the bracket fills the rest of the page.

* **Switching tournament**: the list of tournaments sits on the left of the page. The header's `Tournaments` button folds it to give the bracket the whole width, and opens it again; the choice is kept per browser.
* **`Rules`, `Players`, `Live standings`**: this information opens from the header.
* **Administration**: an administrator gets a row of direct actions under the header (start, finish, reset, hide, edit; finishing and resetting ask for a confirmation in place). The header's `Admin` button folds it; that choice is kept too.

A tournament still open for registration keeps the same header, with the `Join` button (or `Leave`, which asks for a confirmation), and shows the registered players and the teams under it in place of the bracket. On a phone, chips under the selector open the rules, the players, the standings and the administration.

### Tournaments on the home page
On a computer, the **Running tournaments** tab of the home page shows one card per tournament: the game, the number of players, the progress (matches played out of the total) and, for the signed-in player, whether they have a match to play and against whom. A click on the card opens the tournament bracket. Running tournaments come first, then those open for registration, then the finished ones.

### Visual Player Highlight
The connected player's username (or their global/tournament team name) is highlighted in the tournament tree with a tinted background and a thin outline, adapted for both light and dark themes across all bracket formats (Single/Double Elim, Round Robin, FFA).

### Score Entry and Automatic Lock (🔒)
* **Who can enter scores?** Any player taking part in the match (once the opponent is known), or an Administrator. The home page and the Live control tab offer this entry too.
* **TBD Match Scoring**: It is forbidden to enter scores on a match where the opponent is not yet determined (TBD player, ID 0), or on a bye the server settles on its own, even for an administrator. The corresponding input fields are automatically hidden on the frontend, and the backend rejects these scores to prevent bracket corruption.
* **Impossible scores refused**: the server refuses, for everyone, a score that cannot exist: not exactly one score per player or team of the match, a negative score, only one side filled in, a draw in an elimination match (even when the groups allowed draws), a draw when draws are not allowed, anything other than 1 or 0 in win / loss mode, and any entry on a closed tournament (reopen it first). A refused score changes nothing in the tournament, and the message says why.
* **Start and sign-ups**: a tournament already started cannot be started again (the draw would wipe every score: "Reset" first), and nobody can join it after the draw.
* **Intelligent Score Fusion**: Submitted scores are atomically merged with existing data on the backend to prevent race conditions and accidental overwrites in case of simultaneous submissions.
* **Entry delay (5 s)**: After a player confirms, the score can still be cancelled for 5 seconds before it is sent, to catch a typing mistake. An administrator's score goes straight away.
* **Player corrections**: A player can correct a finished match (their own, or their direct opponent's) until the tournament has moved past it. After that, the match is locked (🔒).
* **Admin Override**: An Administrator can always correct a locked score.

### Recursive BYE Resolution
* If a player has no opponent in Round 1 (due to an odd number of participants), the tournament engine detects a `[Player, 0]` match.
* Using the `_is_genuine_bye()` function, the server follows the draw back to Round 1: it checks if the empty slot is a definitive "real" BYE or if it is waiting for a winner from a previous match.
* If it is a BYE, the player is automatically propagated to the next round without any administrator intervention.

---

## 👥 Tournament Team Management (Self-Service)

When the **Use Teams** (`config.use_teams = true`) option is enabled for a tournament:

1. **Team Creation**: Any player registered for the tournament can create their own game team using the `Create a team` button. The creator becomes the owner (`created_by`) and the team captain (`👑`).
2. **Joining a Team**: A registered player who does not have a team sees a `⭐ Join` button on teams that are neither full nor locked.
3. **Size Constraint (`team_size`)**: The backend verifies via the `add_team_member` endpoint that the team size does not exceed the configured limit, returning an HTTP 400 code if it does.
4. **Negative Team IDs**: To distinguish players from teams in the SQLite tables, team IDs in the bracket are negative (`-team_id`). A `config._team_map` dictionary maintains the Name ↔ ID binding for real-time display.
5. **Team Locking & Captain Role (`👑`)**:
   * **3 configurable modes**: Open to all (`open`), Captain-controlled (`captain_only`), or Strict Admin-only (`admin_only`).
   * The team captain can toggle their team lock state in a single click (`🔒`/`🔓`).
   * Players can still leave a locked team voluntarily (preventing unwanted joins without trapping members).
   * Administrators retain full bypass privileges (force assign, assign captain, toggle lock).
6. **Collapsible Team Accordions**: `Collapse all` and `Expand all` buttons in the team view header to easily browse tournaments with dozens of teams.
7. **Live Tournament Editing & Game Swap**: Organizers can update tournament name, custom rules, and swap the associated game (`game_id`) on the fly without losing bracket matches or recorded scores.

![Tournament teams](../../../screenshots/en/tournament_teams.png)

---

## 💰 Closing, Distribution & Points Rollback

### "Close & Distribute" Button (Admin)
Clicking this button triggers the server to calculate the scores and apply the configured points grid:
* `pts_winner`: Points awarded to 1st place.
* `pts_second`: Points awarded to 2nd place.
* `pts_third`: Points awarded to 3rd place.
* `pts_participation`: Points awarded per match played.
* `pts_per_match`: Bonus based on the score, from the value entered (minimum) to twice that value (maximum).

Calculated points are permanently added to the `points` column in the `users` table. In case of team tournaments, all team members are awarded these points individually.

### "Reopen Tournament" Button (Admin Rollback)
If a tournament was closed by mistake:
1. The admin clicks **Reopen** (Réouvrir).
2. The backend retrieves the points distribution history stored in the tournament's `results` (JSON) field.
3. The server subtracts exactly those point deltas from the affected player profiles, bringing the tournament back to **DONE** status without corrupting the general ranking.

---

## 🎛️ Buttons & Key Actions Glossary

### Administrator Side (🛡️)
* **`Start` Button**: Generates the initial bracket from registered participants. Moves the status from `OPEN` to `RUNNING`.
* **`Shuffle / Randomize` Button**: (Only in Team mode, `OPEN` status) Randomly spreads registered players across the teams already created, up to the configured size.
* **`Register All Players` Button** (Bulk Join): Registers all accounts in the SQLite database to the tournament in one go.
* **`Unregister Everyone` Button** (Bulk Leave): Empties the participant list and deletes all created teams for this tournament.
* **`Close & Distribute` Button**: Calculates podiums, awards global points, and sets the status to `CLOSED`.
* **`Reopen Tournament` Button**: Cancels the closing and starts the automatic subtraction of distributed points.
* **Score Override (Admin Input)**: By clicking a match in the bracket (even if locked 🔒), the admin accesses a priority editing panel to correct any score.
* **`Delete` Button (Trash Icon)**: After security confirmation, permanently deletes the tournament and all its associated data (participants, teams).

### Player Side (👥)
* **`Join a tournament` Button** (dashboard, "My Matches" panel): When the player has no match to play, the panel shows how many open tournaments they have not joined yet, and this button opens the first one. If they are already registered everywhere, it reads "Registered, waiting for the start".
* **`Register` / `Unregister` Buttons**: Allows joining or leaving the tournament participant list (only when status is `OPEN`).
* **`Create a Team` Button**: (Only if team mode is enabled, `OPEN` status) Creates an empty team structure. The player becomes the owner (`created_by`).
* **`⭐ Join` Button**: Allows a registered player to join an incomplete team of another player.
* **`Leave Team` Button**: Removes the player from their current team.
* **`Dissolve Team` Button**: (Owner only) Deletes the team and frees all its members.
* **`Enter Score` Button** (on an active match): Opens the score entry panel (subject to the 5s validation cooldown).
