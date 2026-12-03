# 🗺️ Interactive Room Plan

Alanbix's interactive room plan graphically represents the physical layout of the LAN, manages seat assignments, and makes it easy to locate participants.

![Room plan](../../../screenshots/en/room_plan.png)

---

## 🛠️ The Room Editor (Administrator View)

Accessible to administrators from the **Room Map** page, **Edit** button. This editor lets you design the event's physical layout on an interactive 2D canvas.

### Available Elements (toolbar)
The toolbar adds the following elements to the canvas (**+ Table**, then the element list with **+ Element**); you then move them with the mouse:
* **Seat**: The primary element on which a player can sit.
* **Table**: Furniture of different sizes to structure rows.
* **Structural Elements**: Doors, Technical Racks, Projection Screens, **Wi-Fi access points**, generic element.
* **Amenities**: Kitchen corner, Food bar, Restrooms (WC).

![Room Editor](../../../screenshots/en/room_plan_editor.png)

### Actions on Canvas Elements
* **Selection and Movement**: Click a table or an element to select it (blue outline): a panel opens in the corner of the map with its name, seat count, "Auto seats", "Add a seat", **Rotate 90°**, **Duplicate** (a table with its seats, placed on the first free spot below) and **Delete**. Hold the click to move it: **alignment guides** appear when its edges or centre line up with another object, and a stack of tables snaps to an equal gap (pink markers). Clicking the empty map deselects.
* **Clear everything**: empties the map in the editor after a confirmation; Ctrl+Z brings it back until it is saved. On save, players sitting on a seat that no longer exists are freed (true for any deleted seat). The administration's danger zone also has "Room map" to delete it directly.
* **Keyboard**: arrows move the selection (Shift: 5 cells), Del deletes (Enter confirms a table), Ctrl+D duplicates, Esc deselects, Ctrl+Z / Ctrl+Y undo / redo (100 steps), Ctrl+S saves.
* **Unsaved changes**: a "Not saved" mark shows next to the Save button; closing the editor or leaving the page then offers to stay, discard the changes or save.
* **Readability**: seats show their number (`7` rather than `T1_S7`), only the selected table shows its `+` button, and elements (door, kitchen, bar, toilets, rack, screen, Wi-Fi access point) use the app's line icons, on every map (editor, dashboard, projector, welcome).
* **The AI assistant knows the elements**: a player can ask it "where is the Wi-Fi access point?" or "where are the toilets?". It answers with landmarks and a direction ("between Table 2 and Table 3, on the right side of the room"), a rough distance only as an extra, and can suggest the free seats closest to a Wi-Fi access point. `@Alanbix` knows it too in the public chat. So place the Wi-Fi access points, the toilets and the door on the map.
* **Coordinated Rotation**: Clicking the rotation handle of a table (at its right end) and rotating it automatically moves and aligns all associated seats in a circular arc around the table's center.
* **Delete Confirmation (Table)**: Deleting a table displays a visual confirmation overlay (`✓` / `✕`) shown in the middle of the table, in place of its name, to prevent accidental clicks, and automatically cascades deletion to all associated seats.
* **Direct Seat Addition**: Seats go **around** the table, like chairs: one row along the top edge, then one along the bottom edge, centred on its length. A green `+` button (ghost seat) appears at the next free place; clicking it generates a seat with a unique sequential ID (e.g. `T5_S9`). The button skips places covered by another table or seat, and disappears when both rows are full: for more places, make the table longer (a 300-wide table holds 5 seats per side). A seat stays bound to its table by its ID, so it follows the table when it is moved or rotated. A new table is thin (80 deep) and is placed leaving room for its seats. The toolbar's **+ Seat** button keeps going beyond that, on extra rows just above and then below the table. Older maps, with the seats on the table, keep working.
* **Auto seats**: on by default for every new table (which therefore comes with its seats) and for the generator's tables; ticked for the selected table (clicking a table selects it), this box gives the table as many seats as its length holds, and adds or removes them while it is resized. Adding seats one by one is then locked on that table until the box is unticked. A seat a player sits on is never removed: it moves to an extra row.
* **Opens on your seat**: a seated player first sees their seat and neighbours, at a size where names are readable. The **Recenter** button (or the page load, for someone without a seat yet) calculates the bounding box of all elements (tables, seats, decorations) and shows the whole room with a `15px` padding.
* **Readable overview**: when the whole room is on screen and a name would print under 11 px, a taken seat shows the player's avatar, or else their initials ("PH" for PixelHunter), ringed with their team's colour; a free seat shows its number, large. The full name stays in the tooltip and the seat card. Zooming in brings the names back.
* **Save**: **Save** button (or Ctrl+S). The plan is stored in the SQLite `room_map` table and updates live for every player.

---

## 🪑 Seat Assignment

The system manages the association between user accounts and seat IDs placed on the map.

### Self-Service Choice (Player)
* From the public Room Plan view, a logged-in player clicks a free seat: its card opens with **Claim this seat**. A seat already taken cannot be reserved, even when two players click at the same time.
* Their username and avatar immediately appear on the plan for all other users thanks to WebSocket synchronization.
* If the player changes their mind, the **Vacate seat** link at the top of the page frees their seat.
* The administrator can lock seating: players then can neither choose nor leave a seat.

![Room Plan Zoom](../../../screenshots/en/room_plan_zoom.png)

### A seat's card
Clicking a seat opens its card: a bubble beside the chair on a computer, a panel at the bottom of the screen on a phone. It closes with the cross, Escape or a click elsewhere; clicking another seat opens that seat's card instead.
* **The seated player**: avatar, username, **Online / Offline**, team, and a **Teammate** tag when they are on your team.
* **Their match to play**: for each running tournament, the ready match they are called to ("PixelHunter vs CyberWolf"). **View** opens the tournament centred on that match, outlined in orange for a few seconds.
* **Send a message** opens the conversation with them; on your own seat, the button becomes **Release my seat**.

![A seat's card (administrator)](../../../screenshots/en/room_plan_card.png)

### Administration and Manual Assignment
* **Drag and drop**: the administrator picks up a seated player and drops them on another seat (on a phone, a long press on the seat, then slide). On a free seat the player moves there; on a taken seat the two players **swap seats** at once.
* **Players to seat**: under the map, this bar lists the players without a seat. Drag one onto a seat, or click them and then the seat. Dropped on a taken seat, they first ask "Replace DragonByte with Basalt?" in the card; the occupant then goes back to the list. Dragging a seated player onto this bar frees their seat.
* **The card's Administration part**: below what a player sees, **Free the seat** and **Manage player**, which opens the same player card as Administration › Players. On a free seat, the card also lists the players to seat.
* The server always refuses two players on one seat.
* **"Vacate All" Button (Bulk Unassign)**: Located in the header of the admin editor. This button sends a `POST /room/admin-unassign-all` request to the backend to instantly unassign all players in the room in one go (handy when resetting the event). A "Yes, free all" confirmation is asked first.
* **Empty map**: while no table or seat exists, the page shows an explanation; administrators get a "Draw the map" button that opens the editor.

---

## 🖱️ Advanced Navigation: Cursor-Centered Zoom

To deliver a fluid experience, the room plan features a 2D manipulation engine (Pan & Zoom) written in Vanilla JS without any heavy external dependencies.

* **Centered Zoom**: Using the mouse wheel zooms directly toward the physical position of the mouse pointer (and not toward the top-left corner of the container).
* **Pan (Movement)**: Hold down the left mouse button (or drag with a finger on tablets/mobiles) to pan the map.
* **Drag-Threshold Security Filter**: The system applies a minimum pixel threshold before validating a drag movement. This prevents accidentally moving the map when a player simply wants to click their seat.

---

## 🔗 Synergy with Tournament Brackets

A unique feature of Alanbix is the cross-referencing of physical location data and the status of tournament matches:
* In the tree of an active tournament, next to each player's username in a match, a small badge shows their seat number (e.g. **T1_S5**).
* **Location Click**: Clicking this seat badge teleports the user directly to the Room Plan view, automatically centers the camera on that player's workstation, and applies a pulsing animation to highlight it.
