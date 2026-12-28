# MeshCore PC: manual

The same content is in the program, in the **Help** tab. [Wersja polska](MANUAL.pl.md)

## Getting started

The program connects to your MeshCore radios over Bluetooth and shows messages, contacts, the map and tools in your browser.

**Connecting a radio:**
- Disconnect the radio from your phone (Bluetooth allows one client at a time).
- Open **Devices** and click **Scan for BLE devices**.
- Enter the PIN shown on the radio and click **Pair (PIN)**, then **Add**.
- Wait until the dot next to the radio turns green. Loading a few hundred contacts takes a while.

When you leave home, **switch the radio off** in the program (**Devices → Disable**) so your phone can connect to it.

Next: [connecting to a radio](#connecting-to-a-radio), [messages](#messages), [contacts](#contacts).

## Connecting to a radio

While connecting you see the stage and the elapsed time: **connecting over Bluetooth**, **reading channels**. The radio is usable right after that (messages, channels, sending) and the contacts load in the background: next to the radio you see **contacts: loaded 174 of 350** and the dot is yellow until the read is finished.

- The program waits up to 40 s for the connection itself. If the radio does not answer, you get an error with a hint and a countdown to the next try.
- The **Reconnect** button (Devices) stops the current attempt and starts from scratch.
- If the contact read is interrupted, the program says so plainly (“the read was interrupted, retrying in … s”) and retries by itself (after 2 s, then every 5 s), and in the meantime **deletes nothing from its memory** based on the incomplete list. In Contacts some entries may be temporarily marked “only here” although they are in the radio. Contacts from successive attempts are **merged**: if the radio leaves out a different set each time, the full table is collected from several attempts. It helps to move the radio closer to the computer, power it from a charger and switch Bluetooth off on your phone.

**Slow read (weak Bluetooth adapter):** if a radio with several hundred contacts never reaches the full count (e.g. “233 of 330” every time) while other computers read it without trouble, the computer's adapter cannot keep up with the long stream. In **Devices** tick **Slow read** for that radio. The program then reads radios **one at a time** and fetches the contacts the stream did not deliver **individually**, with short pauses. Reading takes longer but finishes. A cheap USB Bluetooth 5.x dongle is usually the better fix.
- A radio held by your phone or another program is not visible to the computer.

**Bluetooth link quality:** every radio shows a rating **good / fair / poor** (three bars next to its name at the top and a **BLE link quality** column in Devices). The program cannot read the signal strength of a connected radio (Windows does not provide it), so it rates the link indirectly: the **response time** of the radio to the cheapest command sent every minute (under 0.5 s is good, over 1.5 s is poor), **failed measurements** among the last ten, **link drops in the last 30 minutes** (one gives at most “fair”, three give “poor”; older ones do not lower the grade, the counter starts from zero every time the program starts, the count since start is shown on hover; disconnects caused by the computer going to sleep are not counted) and the **contact loading speed** (below 1.5 contacts per second gives at most “fair”). Drops are also in the radio's event log. Hover to see the numbers.

More: [when something does not work](#when-something-does-not-work).

## Messages

**Channels** are shared by all your radios: the same history, whatever slot the channel sits in on a given radio. You send from the radio selected in the top bar.

**Direct messages** belong to the radio's key: radios with the same key (e.g. V3, Lily and your phone) share their conversations, a radio with a different key has its own. See [key and identity](#key-and-identity).

**Direct message status:**
- The program makes up to 5 tries. The first two use the stored route; from the third it clears the route and sends a flood.
- A green **ACK** means the recipient confirmed reception. **No ACK** does not always mean it did not arrive, the acknowledgement itself may have been lost.
- **Retry (flood)** sends it again, forcing a flood.
- **Show route on map** and the analyzer link appear when one of the radios heard the packet.

**Search:** the box above the conversation list searches the whole history (all channels and conversations). Type one or more words (all must appear; letter case and Polish diacritics do not matter) and narrow it if you like: channels or direct, sender, dates from-to. Clicking a result opens that conversation at the message and highlights it. Newest results come first (up to 100 at a time).

**Unread:** the counter next to a channel or conversation disappears only when you open it (the program remembers this itself, so refreshing the page does not clear it). New messages in an open conversation have a coloured bar on the left and a **new messages** line. Clicking the counter itself or **Mark all as read** marks conversations without opening them.

**“saved route” instead of a hop count:** a private message that arrived over a saved route (direct) shows “saved route” in its header (the radio then reports the value 255). The list of repeaters is used up on the way, so neither the hop count nor the repeaters can be read; this is not an error. You see the real hop count on a message sent by flood (when the route was invalidated).

**Replying on a channel:** a message from someone else has a **↩** button. It inserts `@[Name] ` into the message box (the way people and bots address each other in MeshCore, which the program recognises as a message “to you”) and puts the cursor after it. Clicking again replaces the address instead of adding a second one. The message still has to fit the 160-byte limit together with the name.

**Messages to you on channels:** a message that addresses you (e.g. a bot reply with `@[name]`, `@name` or just the name) gets an amber bar and the note **↩ to you**. A bot reply **without a name** that arrives within 45 s after your own message on the same channel is marked with a dashed bar as **probably for you**; if someone else asked in that time it is not marked. Next to the counter of a channel there is an **@N** marker with the number of unread messages addressed to you.

## Contacts

The list shows every node the program knows and marks which are in the radio's memory and which only in the program database (the radio has a limit of 350 contacts and overwrites the oldest).

- **Contacts from:** choose a radio or **all radios**. With all radios, each contact shows which radios have it.
- **Restore to radio** writes a node known only to the program back into the radio.
- A star marks a favourite; the radio overwrites favourites last.
- **Add contact** accepts an analyzer link or a QR code and fills in the name, type and position by itself.
- **Missing positions** are filled in automatically from the node database and from Litescope (only the public key is sent) and written to the radio; favourites stay only in the program. You can switch this off above the list.
- **Copy favourites to** moves favourites to another radio.

The radio's contact settings (overwrite, node types, event log) are in **Devices → Contacts in the radio**.

## Watched contacts

The **🔕 watch** bell next to a contact (in Contacts or above a conversation) turns on a pop-up: when that contact sends you a direct message, a window appears with the text and a quick reply box.

- The reply goes out through the radio that received the message, and the window shows the ACK.
- Further messages from that person are added to the same window.
- Switch the sound off with the **sound** box in the window. When the tab is in the background the browser also shows a system notification (allow it when asked).
- The pop-up only works while the program's page is open.

## Channels

Radios with the same key have the same channels: a channel added on one is added to the others when they connect (into free slots, nothing is overwritten).

- **Adding** a channel: Devices → Channels. A name starting with # derives its key from the name, other names need a hex key.
- **Deleting in the program** removes the channel from all your radios. Deleting it only on the phone is not enough, it comes back when the phone connects to the computer.
- The test in the Tests tab uses the **#bot** channel, wherever it sits.
- A radio with a different key has its own channels and is not synchronised.

## Key and identity

Every radio has a key. To other users, the key is you.

- **The same key** (clones): one identity. A direct message can reach several radios at once and each sends an ACK. The sender sees "delivered" even if your phone was out of range at the time; the message then waits in the program on your computer.
- **A different key**: a separate identity with its own conversations, contacts and channels.
- Messages are not synchronised between radios: each has what it heard itself. In the program you see the messages of all radios connected to the computer.
- You always send from the radio selected in the top bar.

## Reception range

Map → **Reception range** shows who your radios hear **directly** and with what SNR. The colour of a point is the best SNR (red weak, green good), line width is the number of packets.

Choose the **Source**:
- **all my radios** or one radio: what it hears itself (the last repeater on a packet's route and nearby adverts),
- **repeater neighbours: …**: the neighbour list of a repeater you query, drawn from its position. You query a repeater in the Repeaters tab (**Poll every…**); it needs a password, the guest password is enough.

**Before and after** (e.g. after changing an antenna): set the **change marker: today**, wait a few days, then choose **Before the change** or **Difference**. In the difference, newly heard nodes get a blue ring, the others show the SNR change, and nodes that disappeared get a dotted ring.

**Excluding:** a node that should not count (e.g. a radio that stood next to the computer) is excluded in its panel. It disappears from the map, its history is deleted and it is no longer counted; **Excluded (N)** lets you restore it.

**Limits:** this is reception range, not transmit range. Short route hashes (1–2 B) sometimes match several repeaters, the program does not guess such nodes. Data is collected only while the program is running; statistics older than a year are deleted.

## Repeaters

This tab reads and operates repeaters over the radio (the repeater does not have to be connected to the computer).

- **Login:** the admin password gives full control, the guest password is enough to read the **status** and the **neighbour list**. Commands and reading the configuration need the admin password.

**Guest:** a repeater does not answer a radio that has not logged in to it. Select the repeater, type the guest password (if none is set, leave the field **empty**), click **Log in**, then **Status**.

**Repeater health:** below the buttons you see tiles (battery, noise, CRC errors, SNR, RSSI, uptime) from the latest collected samples and a one-line verdict, without sending anything over the radio. Hover a tile, value, neighbour or chart to see exact numbers. The legend above the charts shows or hides individual radios.
- **CRC errors** appear twice: over **24 h** (the general picture, and the basis of the verdict) and over **1 h** (the "right now" state). The 1 h tile counts only samples from the last hour, so it quickly shows short disturbances; it needs a few samples and shows "-" without them. Colours: good up to 15%, poor above 40%.
- The **charts** have a **smooth** switch (a moving average, the line passes through dots at the real measurements), and periods without data are shaded so you can see where nothing was collected.
- **Status:** voltage, noise, received and erroneous packets, uptime. The noise and error charts grow with polling.
- **Interference by hour and weekday** (at the bottom of the tab): a heat map of the noise floor or CRC errors over the chosen period (7–90 days), for a repeater or one of your radios. Rows are weekdays, columns are hours, colour runs from green (quiet) to red (loud), with averages below and on the right. The summary names the best and worst time and the weekday/weekend difference, so you can see whether interference has regular times (e.g. in the evening) or is random. It needs collected samples (**collect status every…**).
- **Poll every…** records the status regularly (and once an hour the neighbour list for the range statistics). It polls **any connected radio that knows the repeater** (the selected one first); if that one is disabled or fails, the program uses another and retries after 3 minutes.
- Do not log in to someone else's repeater without its owner's permission.

## Network topology

**Topology** shows **who hears whom**: nodes (repeaters, rooms and others) joined wherever a packet is seen to have gone from one to the other. Open the **Topology** tab: it is the same map with the **Network (who hears whom)** layer on (you can also tick the layer on the **Map** tab). It is built from the receive log (consecutive repeaters on a packet's route, the last of them and your radios, an advert's sender and the first repeater) and from the neighbour lists of repeaters you poll. Everything is drawn over the map (offline or OpenStreetMap), so nodes stand where they really are.

- **Period** is 1 to 24 hours: a shorter one shows the state “right now”, a longer one the traffic of the whole day. Changing the period sets a sensible threshold of **packets per link** (1 for an hour, 3 for a day) that you can change; when there is little traffic the program lowers it to 1 by itself. It filters out accidental, one-off links. Also: a minimum **SNR**, **repeaters and rooms only** and **backbone only** (hides nodes with a single link).
- A node's size grows with the number of routes that went through it. Line width is the number of packets, colour is the SNR where known (green good, yellow fair, red poor, grey: no measurement).
- **Clicking a node** dims the rest, lists its neighbours in the panel below the map and labels only them. Zooming in reveals the names.
- **Key nodes:** the table below the map shows, for every repeater, how many known nodes would stop being reachable from your radios if it went silent. A red outline on the map means many (your own repeater usually wins, as most traffic goes through it).
- **Animations:** when a radio receives a packet, a bright pulse runs along its route (sender, consecutive repeaters, you) and the node it reached glows briefly. You see which repeaters are active right now. A pulse is drawn only where the next nodes are known; an unrecognised hash breaks the route. The **animations** switch turns them off (off by default when the system has “reduce motion” on).
- **History:** the row under the filters replays the packets from the receive log sped up (from the last hour up to a day; speed ×60 to ×7200), with a time slider and pause. It shows times of day, outages and whether a node goes quiet at regular times. With a very large number of packets the program plays every n-th one (and says so).

**Limits:** a route hash (1–2 B) is sometimes ambiguous. The program does not guess such a repeater but breaks the chain, so some links may be missing. This is an estimate from what your radios heard, not the complete network.

## #bot tests

The Tests tab sends a short message (e.g. T, P, Mt) to the **#bot** channel and waits for a bot reply. **This is transmitting on a real, shared channel**, so do not do it needlessly.

Result:
- **green**: a bot replied with your name (written in any way); if several bots replied, all are shown,
- **yellow** "probably for you": a bot replied without a name right after your query. If someone else also asked at that time, the program says so,
- **red** "NONE": nothing arrived while listening.

The channel must be called **#bot** (its slot in the radio does not matter).

## Channel bot

An optional **bot** replies to other people's commands on a chosen channel (e.g. `#test`). It is **off by default**, and once on it **transmits on a real, shared channel**, so start with a test channel.

**Settings (Bot tab):** the radio that replies (e.g. the LilyGo on the server: just one, so there are no double replies), the channel, the command prefix (default `!`), the enabled commands, the repeater for the status command and the limits.

**Commands:**
- `!ping`: briefly how it received the question (number of hops, SNR), e.g. `🏓 @[Tal] pong! 3 hop | SNR 7.5 dB`,
- `!path` (also `!patch` and `!trasa`): the route through the repeaters and the distance to the asker, when they can be worked out, e.g. `📡 @[Tal] 3 hop: WAW-RAKOW > GROCHOW > Kabaty | SNR 7.5 dB | 📍 12.4 km`. It gives the route only when the packet was matched unambiguously in the receive log (otherwise “route unknown”) and the distance only when the sender has a known position; long routes are shortened, and a repeater whose name we do not know (or whose hash matches several nodes) is shown as its **bare hash** (e.g. `42b2`), which you can look up on Letsmesh,
- `!status`: the state of the chosen repeater from the collected samples (battery, noise, CRC errors over the last hour, uptime, age of the data); nothing is sent to the repeater over the radio,
- `!czas`: the time (Polish time),
- `!help`: lists the enabled commands.
Unknown and disabled commands are ignored without a reply.

**Rules so it does not harm the channel:**
- at most one reply on the channel per 30 s (minimum 10 s) and one per sender per minute (minimum 20 s); over the limit the bot stays silent and notes it in the log,
- a **hard hourly limit**: at most 20 replies per hour (adjustable, 1–120), counted from the database of sent messages, so it does not reset when the program restarts; it is a safeguard in case the bot gets drawn into an exchange with a foreign bot,
- it does not reply to senders with “bot” in their name (can be turned off), to senders on the ignore list or to itself, so it cannot get into a loop with another bot. Messages from **your other radios** (e.g. the Lily) are ignored by default; the option **also answer messages from my other radios** (for tests) changes that, but the bot radio never answers its own messages,
- it answers with one short message (the channel message limit), after a short random delay,
- right after a radio connects (the first 30 s) it does not reply, because the radio then hands over backlog messages,
- it changes nothing in the radios or repeaters; the bot's settings are blocked over remote access.

**Bot-only radio:** in the Bot tab, in the **Bot radio** card, you can mark a radio as **bot only**. Such a radio does not load contacts (it connects faster and more reliably) and transmits nothing but the bot's replies: it will not send chat messages or a bulk advert and does not take part in tests, ping or trace. Other radios work as before. With **answer only messages heard by the bot radio itself** on (the default), the bot replies only to what its own radio received, and the hops, SNR and route in the reply come from that radio, not from another one that happened to hear the message first.

**How to add a radio that already has its own key without importing anything from it:** in the Bot tab, in the **Bot radio** card, use **Find and add a new bot radio** (or tick “the radio being added is for the bot only” in the Devices tab before adding). The radio is then in “bot only” mode from the **very first connection** and the program imports nothing from it: no contacts, no private messages, no messages queued in the radio (it accepts only fresh ones, up to 3 minutes old by the sender's timestamp, heard on air), no adverts from its table, no foreign channels and no receive log of its own in the database. Only what the bot needs stays in memory (route, echo). Only then run the wizard. If the radio was added earlier as a normal one, what the program already read from it stays in the database; the bot-only mode applies from the next connection.

**The “Set up the bot radio…” wizard** walks through the whole configuration of a radio (BLE, companion firmware), also one that already has its own key:
1. A **safety backup** of the radio's current state, including the private key (backups with the key are unavailable over remote access and do not belong in the repository).
2. The radio **name** (e.g. ChairForceOneBOT), the **radio position** (a bot without a position makes no sense): a typed one wins; if left empty the position the radio already has stays, and if the radio has none it is copied from the source; if there is none anywhere the wizard asks for latitude and longitude. The wizard **always turns on sharing the position in adverts**, so others will see it on maps. Optionally **copying from another connected radio**: radio parameters, power, scope and path hash mode, plus selected **channels with their channel keys** (the bot needs the same channel).
3. Always: automatic contact adding off and manual add mode on, so the bot radio does not collect contacts. Optionally **removing the contacts** from the radio.
4. **Identity:** keep the current key or a **new key** (Ed25519 generated by the program; while generating it avoids key prefixes that collide with known repeaters). The private key stays on the server and is never shown. After writing it the radio restarts and the program checks that the public key read back from the radio matches the generated one.
5. Optionally **one advert (flood)** at the end, so others can see the new radio. It is the only thing the wizard transmits.
6. The radio is marked bot-only and selected as the bot radio, and the program saves a **bot profile**.

The radio's **position** can also be changed at any time in the **Bot radio** card (latitude/longitude fields and the **Set position** button), without running the wizard.

The **bot profile** (settings, channels and key) can be saved at any time with **Save bot profile** and **restored to another radio** (e.g. after a failure): the radio gets the same settings and the same key, so the bot keeps its identity. The wizard and profiles are blocked over remote access.

**Reply preview** shows what the bot would answer without sending anything. **Bot log** shows who asked what and what the bot did (or why it skipped).

## Updates

The **Updates** tab shows the **installation type** at the top, because each one updates differently:
- **Windows, installed with `install.bat`:** the program **itself** compares its files with the GitHub repository every hour (by checksums, no git needed); when there is a newer version it downloads it, installs it and restarts (for 1–3 minutes): it backs up the previous one, keeps your data and rolls back on error. It does not restart while messages are being sent (it waits up to 30 minutes). A version that failed to install is not retried over and over: the program waits for a newer one. Turn the automation off with the **Install updates automatically** switch; the button installs on demand. Never remotely.
- **Linux server (`--auto-update`):** it updates itself. A timer pulls the `main` branch every 5 minutes, restarts the service and checks that it came up; if not, it goes back to the previous version and does not retry the bad one. The tab shows whether the timer is active and whether a version was rejected. See [Linux server](#linux-server).
- **A git clone (also on Windows, e.g. a working copy):** update with `git pull` and a restart. The install button is disabled.
- **An unpacked ZIP without the installer:** download a new ZIP and run the installer (Windows: `install.bat`, Linux: `./install.sh`).

When the files on disk are newer than the running program (after `git pull` or an update), the tab notices and asks for a **restart**: the version number in the header changes only after it.

The version number (1.0.N) grows with every change. After an update the program shows a **What's new** window, and the full list is at the end of this help.

**Database and retention** (the card below the updates): shows the size of the database file, the number of entries, and the size and oldest entry of every table. Once a day the program deletes old entries of the **receive log** (older than 30 days by default) and of the noise and CRC **measurements** (older than 365 days) by itself; only these two tables grow forever (roughly 1 MB per day, about 300–470 MB a year if never pruned). Messages, nodes, channels and coverage stay (coverage has its own one-year limit). You change the periods on the card (0 = do not prune; they apply from the next pruning). **Prune now** does it immediately, and when a lot of entries are about to disappear at once (5000 or more) the program first makes a copy of the database in the backup folder (the last two are kept). After pruning, the free space inside the file is reused, so the file stops growing; **Compact the database** shrinks the file itself (the program does not respond for a few seconds and needs free disk space of about 1.3 times the database size). Pruning and compacting are blocked over remote access.

## Linux server

The program can run around the clock on a Linux server (e.g. a Proxmox virtual machine with a Bluetooth adapter) and be reached in a browser from any device on the local network: `http://SERVER_ADDRESS:8765`.

- **Install:** `sudo ./install.sh --server` (a plain install without root: `./install.sh`, start with `./start.sh`). The installer adds the missing packages, creates a systemd service and asks for a password. With `--auto-update` the server fetches new versions from GitHub by itself (every 5 minutes) and goes back to the previous one if the new one does not start. Uninstall: `./uninstall.sh`.
- **Password:** access from the local network requires a login (at least 12 characters; with no password set, connections are refused). A browser on the server itself is not asked. Change the password with `venv/bin/python server.py --set-password`.
- **Pairing the radio with a PIN** works on Linux too: Devices → Scan → PIN → Pair.
- A radio talks to one client at a time: when the server holds it, your phone will not see it. So add each radio only where it should run (e.g. the LilyGo only on the server).
- Details (Bluetooth in a virtual machine, copying data from Windows): `docs/LINUX.md`.

## Remote access

Optional access to the program from a phone or another computer through a Cloudflare tunnel, started on demand and protected by a password and TOTP. Some operations (changing settings, installing updates, keys) are blocked over remote access. Read SECURITY.md in the repository before enabling it.

**Tailscale** (a private network, no public address) is a second, independent way in: choose it in the installer (or install Tailscale yourself) and in the **Remote access** tab tick *allow access through Tailscale* (needs a password; off by default, so installing alone opens nothing). For HTTPS tick *HTTPS through Tailscale*. Requests through Tailscale follow the same rules as the tunnel (password, safe-mode restrictions) and do not need the Cloudflare tunnel to be on. The card shows whether Tailscale is installed and connected, and the address to type on your phone.

**Installing and removing from the program:** the Cloudflare card has *Install cloudflared* (downloads the official file from GitHub into the bin folder, with its SHA256 and, on Windows, the Cloudflare signature checked; no administrator rights) and *Remove cloudflared from the program* (deletes the file and clears the saved tunnel token; one installed on the system stays; only while the tunnel is off). On Windows the Tailscale card has *Install Tailscale (winget)* (Windows asks for administrator approval), *Disconnect from MeshCore* (turns off access and HTTPS serve, the Tailscale program stays) and *Uninstall Tailscale* (only if MeshCore installed it). On Linux installing and uninstalling the Tailscale program need root, so the card shows the command. From the command line `install.sh --remote-only --remote ...`, `install.sh --remote-remove ...`, `install.bat -RemoteOnly -Remote ...` and `install.bat -RemoveRemote ...` do the same; the program is uninstalled only when MeshCore installed it (a marker in the data).

## When something does not work

**The radio is stuck on "connecting":** use **Reconnect**. If the radio does not show up in the BLE scan: check the power, press RST, disconnect it on your phone. If it keeps vanishing after a reset (and is not visible over USB either), it is usually hardware: power, cable or socket.

**Error "pair the device with the computer":** Windows has no pairing yet. Devices → Scan → PIN → Pair.

**Your phone cannot connect to the radio:** the computer is holding it. Click **Disable** next to it in the program.

**An empty or odd entry in the device list** (no address): remove it and add the radio through scanning.

**Contacts vanish from the radio:** the radio has a limit of 350 and overwrites the oldest. The program remembers all of them in its database (**Restore to radio**). Event view: Devices → Contacts in the radio.

**The #bot test is red although the bot replied:** see [#bot tests](#bot-tests). The reply may have had no name in it; also check that the radio has a channel called #bot.

**No route shown for a message:** the route is shown only when one of the radios connected to the computer heard the packet.

**A new feature is not visible after an update:** refresh the page with Ctrl+F5.

## What's new

**1.0.74**

- A message that arrived over a saved route (direct) shows “saved route” in its header instead of the misleading “255 hop”; bot replies no longer print such a value either.

**1.0.73**

- **Remote access through Tailscale** (a private network) next to the Cloudflare tunnel: a card in the Remote access tab (status, address, access and HTTPS switches), chosen at install time on Windows and Linux (`-Remote` / `--remote`). Off by default, needs a password and has the same restrictions as the tunnel. Adding and removing later: buttons in the program (cloudflared; Tailscale on Windows), `--remote-only` / `--remote-remove` and `-RemoteOnly` / `-RemoveRemote` in the installers; uninstalling asks what to do with remote access, and the Tailscale program is removed only if MeshCore installed it. **Database:** once a day the program prunes old receive log entries (30 days) and measurements (365 days) by itself; the “Database and retention” card in the Updates tab shows the sizes, lets you change the periods, prune right away and compact the file.

**1.0.72**

- `!path`: a repeater with an unknown name is shown as its hash (e.g. `42b2`) instead of “?”.

**1.0.71**

- The bot has a **hard hourly reply limit** (20 per hour by default, adjustable 1–120), counted from the database so it survives a restart; once exceeded the bot stays silent and notes it in the log.

**1.0.70**

- On a channel, a message from someone else has a **↩** button: it inserts `@[Name] ` in the message box to reply to that person.

**1.0.69**

- The bot radio wizard requires a position (a bot without a position makes no sense): a typed one wins, otherwise the radio's own stays, then the source's, and if there is none it asks you to enter one. It always turns on sharing the position in adverts. Bot: the option **also answer messages from my other radios** (off by default), for tests from your own radio; the bot radio never answers itself.

**1.0.68**

- The bot radio wizard no longer resets location sharing in adverts or telemetry: it changes only the contact add mode and leaves the other settings as the radio had them (or as the source radio has them).

**1.0.67**

- `!path` gives the route more often: the packet is looked up in the receive log by the message text, not only by hop count and SNR (on a busy channel many packets look alike).

**1.0.66**

- The bot radio can be **found, paired and added straight from the Bot tab**; in “bot only” mode the program imports nothing from the radio from the very first connection (contacts, private messages, queued messages, foreign channels, adverts from its table, the receive log in the database). The radio position can also be set outside the wizard.

**1.0.65**

- **Bot-only radio** and the **Set up the bot radio…** wizard (Bot tab): full configuration of a radio (name, parameters, channels with keys, a new key with verification, advert), saving and restoring a bot profile. The bot answers only what its own radio heard and says what is wrong when it cannot (no radio or channel).

**1.0.64**

- Fixed the “no repeat heard” status for longer messages (including bot replies): the echo was there but the program did not recognise it.

**1.0.63**

- The bot waits longer before replying when the message came over more hops (4 s + 2 s per hop), so it does not collide with the wave of repeats.

**1.0.62**

- Bot: **`!ping`** is short (hops and SNR) and the new **`!path`** command gives the route through the repeaters and the distance to the asker when they can be worked out.

**1.0.61**

- **Channel bot** (Bot tab, off by default): answers `!ping`, `!status`, `!czas`, `!help` on a chosen channel with a chosen radio, with limits and protection against loops with other bots, with a reply preview and a log.

**1.0.60**

- The **Topology** tab is back in the menu as a shortcut: it opens the map with the network layer on (**Map** from the menu shows the plain map).

**1.0.59**

- **Topology is now on the map** (Map tab, “Network” layer): the separate, hard-to-read graph is gone. A period from 1 to 24 hours (with a sensible packet threshold for each), a key-nodes table below the map.

**1.0.58**

- **Windows updates itself:** every hour it checks GitHub and, when a newer version exists, downloads it, installs it and restarts the program (not while messages are being sent). An **Install updates automatically** switch in the Updates tab.

**1.0.56**

- **Animations on the network map:** pulses travel along the links when a radio receives a packet (live), nodes a packet reached glow briefly, and the layer and selection fade in smoothly. An **animations** switch (off by default when the system says “reduce motion”).
- **History replay:** packets from the last hour up to a day played back sped up (×60 to ×7200), with a time slider and pause.
- The **Updates** tab tells the installation types apart (Windows installer, Linux server, git clone, ZIP), shows the state of the server's automatic updates and asks for a restart when the files on disk are newer than the running program.

**1.0.55**

- **Map: a “Network (who hears whom)” layer**: links between repeaters over the map with filters (period, minimum packets, SNR, repeaters only, backbone only); clicking a node shows its neighbours.
- Fixed hiding of settings rows (e.g. reception range) that stayed visible on the Map even when turned off.

**1.0.54**

- **Message search** (the whole history, several words, sender, dates; a click opens the conversation at the message).
- **Topology**: a “who hears whom” graph from the receive log, with a rating of key nodes.
- **Interference by hour and weekday**: a heat map of noise and CRC errors in Repeaters.
- Fix for **trace with a 4 B hash** (correct flags, lengths 1, 2, 4, 8 B allowed).

**1.0.53**

- **Linux**: the `install.sh` installer (plain, and server mode with a systemd service and auto-update), `start.sh`, `uninstall.sh`; a new help chapter about the server and an English guide.

**1.0.52**

- **Repeaters**: an extra **CRC errors (1 h)** tile shows the “right now” state next to the existing 24 h one.

**1.0.51**

- **Pairing with a PIN on Linux** (BlueZ): the **Pair (PIN)** button now works there too.

**1.0.49**

- **Server on the local network**: the program can listen on the network (`MESHCORE_HOST`), connections from other computers need a password (`--set-password`). On Linux, updates from GitHub every 5 minutes with an automatic rollback.

**1.0.48**

- **Repeater charts**: a **smooth** switch, dots at the real measurements, shaded periods without data, a tooltip with the nearest sample.

**1.0.47**

- The repeater status is collected through **any connected radio that knows it** (not only the configured one); the age of the data is shown per repeater, not per radio.

**1.0.46**

- **Disabling a radio** while it is connecting cancels the connection (the radio no longer switches itself back on).

**1.0.45**

- A message to a contact that is not in the radio: the program asks whether to add it to the radio, and sends it.

**1.0.44**

- **Trace** is now drawn as a chain of repeaters with coloured links and SNR both ways, the weakest link, automatic retries and returning the same way by default.
- Ping shows the attempts in colour and explains when a repeater needs a login.

**1.0.43**

- Disconnects caused by the computer going to sleep no longer lower the Bluetooth link grade.

**1.0.42**

- **Repeaters** are easier to read: health tiles with a verdict (battery, noise, CRC errors, SNR, RSSI, uptime), status grouped in human units, neighbours with an SNR bar and distance.
- Charts: exact values on hover, pick radios in the legend (the repeater by default), averaged lines and fixed false spikes.

**1.0.41**

- **Slow read** of contacts (Devices, per radio): for weak Bluetooth adapters that lose contacts. Radios are read one at a time and missing contacts are fetched individually, also when the read breaks off halfway.
- The Bluetooth link drop counter starts from zero every time the program starts.

**1.0.40**

- The Bluetooth link indicator shows the current state: only drops from the last 30 minutes lower the grade, not the whole day.

**1.0.37**

- Contacts from successive read attempts are merged: when the radio leaves out a different set each time, the full table is collected from several attempts instead of hanging at “330 of 330”.
- Diagnostics for a failed contact read: the console and the radio's event log show how many contacts arrived, whether the radio finished by itself, which were the last ones and which are missing; the banner in Contacts says at which contact the read ends.

**1.0.34**

- Faster contact reading: an interrupted read is detected after 15 s without new contacts (instead of a minute), a read is accepted as complete when all announced contacts have arrived, and retries come after 2 s, then every 5 s.

**1.0.32**

- **Bluetooth link quality** for every radio: a good / fair / poor rating from the response time, drops in 24 h and the contact loading speed.
- The reason for a failed contact read is printed in the console.

**1.0.31**

- Contacts load **in the background**: the radio is usable after a few seconds, progress is shown next to the radio (“loaded 174 of 350”), and an interrupted read is reported and retried automatically.

**1.0.30**

- Messages **to you** on channels have their own highlight (in any way of writing the name), nameless bot replies are marked “probably for you”, and a channel shows an **@** counter.

**1.0.29**

- **Unread** is remembered by the program: the counter goes away only when you open the conversation, new messages are highlighted, and the counter and the **Mark all as read** button let you clear them without opening.

**1.0.27**

- A **← Back to …** button in Help after opening it from a “?” button.

**1.0.26**

- A **Help** tab with search and “?” buttons next to the trickier features.
- A **What's new** window after an update.

**1.0.25**

- **Reception range** on the map: colour by SNR, sources (radios and polled repeaters), before and after an antenna change, excluding nodes.

**1.0.24**

- Connecting to a radio: visible stage and time, a 40 s limit, a countdown to the retry and a **Reconnect** button.

**1.0.23**

- **Watched contacts**: a bell next to a contact and a pop-up with quick reply, sound and notification.

**1.0.22**

- #bot tests recognise the different ways bots address you, show all replies and “probably for you” replies.

**1.0.21**

- Radios with the same key share their **channels** (missing ones are added on connect).
- Channel history follows the channel key, not the slot number.
- A device without an address can no longer be added.

**1.0.20**

- **Direct messages per key**; in Contacts you can choose one radio or all radios.

**1.0.19**

- A route is also shown for an ACK delivered in a PATH packet.

**1.0.18**

- The version number grows with every change (1.0.N).
