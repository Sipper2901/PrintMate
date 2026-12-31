# PrintMate

🇩🇰 [Læs på dansk](README.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PrintMate)](https://github.com/Sipper2901/PrintMate/releases)

**What does your 3D print cost, and is there enough filament?** PrintMate follows your printers, deducts the filament from the spool and works out the price of every print.

<img src="docs/nu.png" width="260" alt="Printers and spools"> <img src="docs/prints.png" width="260" alt="Prints with cost"> <img src="docs/pris.png" width="260" alt="Cost and selling price">

## Features

- 🖨️ **Every 3D printer.** With an integration, with only a power meter, or not connected at all.
- 🧵 **Filament under control.** See what is left on each spool and where it is loaded. You can also weigh it.
- 💨 **Drying filament.** PrintMate knows how long each type can lie open and tells you when a spool should be dried, with temperature and hours. Tap *Dried* when it is done.
- 🏷️ **Labels for the spools.** Print a QR label for each spool under **Filament**. Scan it with your phone to see what is left and load the spool in a printer with one tap. An NFC tag works the same way.
- ⚠️ **A warning before it goes wrong.** Know when a spool is almost empty, or when the running print needs more filament than you have.
- 📋 **Print queue.** Queue your prints, and PrintMate finds a spool with enough on it, a free printer and the cheapest time with [WattMate](https://github.com/Sipper2901/WattMate). You are told when it is time. You start the print yourself.
- 📦 **Orders.** Write down who wants what, the price, the deadline and whether it is paid. You are told the day before the deadline if it isn't printed. Under **Price** you can make an order straight from the sale price.
- 📄 **Price quote.** Make a tidy quote for the person ordering: print it, save it as a PDF, or copy it as a message. Make it from an order or straight from **Price**, also with a picture of the model. What it costs you is not included.
- 💵 **What do you earn on it?** Choose the order on the print, and filament, power and wear are taken off the price, also for the prints that failed. If you print the order from the queue, it happens by itself. The amount is before VAT and tax.
- 🔩 **Nozzles and plates.** See which nozzle and plate are in the printer, and how many hours they have run. Be told when they should be replaced, and tap *It's replaced*.
- 📷 **Camera and pause.** See the print on the card and in the message, and pause it from there, when the printer's integration has a camera and buttons.
- 🛑 **Stopped.** Get a message right away when the printer pauses by itself.
- 🎙️ **Ask Assist:** *How far is the print?*, *How much filament is left?* or *Pause the printer*.
- 💰 **The cost of every print:** filament, power and wear on the printer. Failed prints count as waste.
- 🪙 **Budget.** Enter what you want to spend on filament and power each month. See how much is left, and be told when 80% is used and when all of it is.
- 🏷️ **Selling price.** Add labour, waste, profit and VAT, also per item.
- 📄 **Read the file from the slicer.** Choose a gcode, bgcode or 3mf, and grams and time fill in by themselves. Remember the file, and the filament is deducted once it is printed.
- 🧊 **See a 3D model before slicing.** Choose an STL or 3MF under **Price** and get a picture, dimensions and a rough estimate of filament and cost.
- 🎨 **Several colours.** Up to 32 slots, such as an AMS or a Prusa XL with five heads.
- 🔔 **A message on your phone** when a print is done, with cost and time.
- 📷 **A picture of every print.** If the printer has a camera, a picture is taken when the print ends. You can also add one yourself.
- 📊 **How often does it fail?** See for each material and printer how many prints have failed, and what it has cost. Also choose **why** it failed, such as coming off the plate. Then you see what goes wrong most often and get a tip. You can choose the reason straight from the message on your phone.
- 💾 **Export and import** of everything as one file. The pictures are only in the shared backup under ✨.
- 🎨 **Your own look.** Tap the palette at the top and choose colour, style and light or dark. It follows you on every screen.

## Which printers?

| Your printer | How it works |
|---|---|
| Bambu Lab, PrusaLink, OctoPrint, Moonraker (Klipper), Elegoo, Creality and others with an integration in Home Assistant | PrintMate finds the printer and its sensors by itself. You can always change them |
| A printer with a power meter, such as a smart plug | PrintMate sees from the power when it prints |
| A printer with nothing | You enter prints yourself, or let an automation do it |

The amount of filament used comes from the first of these that exists:

1. A file you asked PrintMate to remember under **Price**.
2. The printer's own sensor. Bambu Lab and Klipper have one. Many others don't.
3. You. PrintMate shows the print under *Filament missing*, and you enter the grams.

Open a spool under **Filament**. **Print again with the remainder** shows up to ten successful single-spool prints using the same material and diameter with a 10% margin. Check the actual weight and slicer estimate before starting.

## ✨ All Mate apps in one

Open **✨ → Customize home** to choose favorites, large text, simple view, today’s schedule and monthly savings. These settings apply across updated Mate apps for your account in this browser. Simple view puts remaining shortcuts under **All tools**. Use **Reset layout** to return to defaults.

Tap ✨ at the top. The menu is the same in all seven apps and only shows what your apps can use.

- ☀️ **Today.** The most important things from every app in one place. In the evening it also shows what is open or on before you go to bed.
- 📷 **Scan anything.** Take a photo of a receipt, a bottle, a filament spool, a parcel message or a rating plate, and the right app opens with the fields filled in. It needs an AI that can read photos. The photo is only sent to the one you have chosen in Home Assistant.
- 🎉 **Guests** and 🧳 **We're going away.** One tap gets every app ready for your guests, or puts the home on pause until you are back.
- 💰 **Saved.** What the apps have saved you this month and this year. Estimates are marked.
- 🔔 **Notifications.** Quiet at night, wait until I'm home, and several messages gathered into one. Smoke, water, timers and other urgent things always get through.
- 🔎 **Search everything.** Type *drill*, for example, and it looks through all your Mate apps at once.
- 📅 **The week ahead.** Bins, appointments, tasks, dinners, birthdays and warranties for the next seven days. Choose a phone to get it as one weekly message too.
- ↩️ **Undo.** When you delete something, a button right afterwards puts it back.
- 🚀 **Get started.** See what the app has found in your Home Assistant and set it up with one tap.
- 🌙 **Good night.** The last things before bed: what is open or switched on, what happens tomorrow, and what needs to come out of the freezer.
- 🩺 **Health check.** One tap shows whether all your apps are well and what you can do if something isn't. If an app can't save or fetch data for a day, you're told on the phone you choose.
- 💾 **Backup of all apps.** One tap gives you one file with everything from all your Mate apps, including photos, receipts and 3D models. When you import it again, you first see what is in it and choose which apps to use it for. Passwords and keys are not included. Keep the file where only you can get to it.
- 🗓️ **Automatic backup.** Switch it on, and a backup is saved every week in the folder `mates_backup` next to your configuration. The four newest are kept. Tap *Try* to see whether one works without changing anything. Download a copy to your computer now and then, because the folder is on the same disk.

### Ask Mate and privacy

Open ✨ → Ask Mate. Try *What is happening tomorrow?* or *What is urgent?* You can also pick one of six buttons. Answers use the summary already loaded. Your question stays in the browser. Overlaps mean identical start times in the weekly summary. The assistant does not change settings.

Check the selected image provider under ✨ → Privacy before scanning. Images may leave your home. Mate keeps up to four temporary scans in memory. Each scan is available only to its user for up to five minutes. Receipts forwarded to an app follow that app’s retention rules.

On a shared screen you can hide details in the card. This is a display preference. Use an account with appropriate permissions on shared devices.

```yaml
type: custom:mates-card
private: true
```

Update all installed Mate apps together, restart Home Assistant and reload the browser. Restoring requires confirmation. Select the file again if another preview has replaced it or an hour has passed. Keep backups private. Use only fictional information in bug reports.

### Plan across apps

Open **✨ → Shared plans**, choose Guests, Before a trip or Maintenance, and pick a date in the next seven days. The checklist adapts to connected apps and shows that day's weekly entries. Arrows open apps with dedicated panels.

Checking a step only updates the list. Checks are local to your account in this browser by default. Without local storage, local checks last only while the window is open.

**For multiple devices**, choose **Sync on this device → Enable sync** in Shared plans on each device using the same Home Assistant account. Local checks are added to existing account checks. Home Assistant stores checked steps by date and list for your account, without appointment text. The window covers today and the next six days.

With sync enabled, open lists on the same account automatically show checks added or removed on other devices. Select **Show remaining steps only** to hide completed items. Turn the filter off to change a check.

You can also select **Refresh checks**. After a connection failure, refresh and verify your change. **Use this browser only** starts a blank local list and keeps account checks. If the option is missing, update all installed Mate apps and restart Home Assistant.

In **✨ → The week**, filter by app or show simultaneous starts. The marker requires the same date and time in at least two apps. It does not compare durations.

### Shared menu access

As a Home Assistant administrator, open ✨ → Privacy → Shared menu access. Select an account and save one of these options.

- **Standard access** is the default for existing and new accounts.
- **Count only** shows the number of important items today. The server omits details and blocks shared menu actions, searches and scans.
- **Count only for 1, 8 or 24 hours** blocks access automatically when time runs out.
- **No access** also hides the count.

These controls apply to ✨ and mates-card across updated apps. Administrators retain access. They do not restrict individual apps, notifications or other Home Assistant features. Close existing views after changing access because previously loaded data may remain visible until the next refresh. Update all installed Mate apps together before use.

Open ✨ → Try examples to find overlapping events in a fictional calendar without changing anything in your home.

In **Health check**, copy a report containing fixed categories and counts. It excludes names, entity IDs and log text. Review it before sharing.

## Together with the other Mate apps

- 🛒 **[MenuMate](https://github.com/Sipper2901/MenuMate):** Almost empty spools go on the shopping list by themselves.
- ⚡ **[WattMate](https://github.com/Sipper2901/WattMate):** See the cheapest time for a long print, and get a message when it is now.
- 🔧 **[FixMate](https://github.com/Sipper2901/FixMate):** Get a task after a number of print hours, e.g. oil the rods.
- 📦 **[PostMate](https://github.com/Sipper2901/PostMate):** Was there filament in the parcel? PrintMate opens with the name filled in.

You don't need the other apps. If one isn't installed, anything that belongs to it isn't shown at all.

## Installation

1. Open Marketplace (formerly HACS) in Home Assistant, tap the three dots and choose **Custom repositories**.
2. Add `https://github.com/Sipper2901/PrintMate` as an **Integration**, download PrintMate and restart. Requires Home Assistant 2026.2 or later.
3. Go to **Settings → Devices & services → Add integration** and choose **PrintMate**.
4. Open **PrintMate** in the menu, and choose electricity price and phones under the cog. If you have [WattMate](https://github.com/Sipper2901/WattMate), choose its *Price now*.
5. Add your spools and your printer, and tap the slots to choose which spool is loaded where.

## Actions

| Action | What it does |
|---|---|
| `printmate.add_print` | Records a print. `spool` is the spool's name and `grams` what was used. Optional `printer`, `name`, `hours` and `failed` |
| `printmate.get_spools` | Answers with all spools and what is left. Optional `material` |

The event `printmate_print_done` is sent when a print is done. There are also sensors for filament left, spools almost empty, and prints and cost this month.

## Good to know

- **Diagnostics:** if something is wrong, open *Settings → Devices & services → PrintMate → ⋮ → Download diagnostics*. The file shows how the app is set up, but no names, addresses, notes or codes.
- **An interrupted print** is worked out from how many percent it reached. That is an estimate, so correct it if it matters.
- **Colours and heads:** The first colour in the slicer belongs to slot 1, the next to slot 2 and so on. If you choose another spool under **Price** before remembering the file, its slot is used.
- **Without a power meter** the number of watts you enter is used.
- **The selling price is a calculation**, not advice. If you aren't VAT registered, enter 0 for VAT.
- **The estimate for a 3D model** assumes 0.9 mm walls, bottom and top and the infill you enter. Supports are not included, and you enter the hours yourself. Slice the model to get the real numbers.
- Files are read on your screen and not sent anywhere.
- Only administrators can change printers and settings. Everyone can edit spools and prints.
- Everything stays in your home. PrintMate uses no cloud and no account.

## Get started with ✨

Select **Get started** to try a fictional day and choose beginner or expert view in the shared menu. Use **Personalize** to adjust it later.

**Together** combines today's agenda, urgent updates and your due PostMate tasks. Link your account to a person to see your tasks. See drinks for planned meals or choose a guest menu. Enter runtime, kWh and a deadline for a WattMate price estimate for cooking or printing. Nothing starts automatically. Check spare part and model name matches manually. FixMate tasks appear in RoomMate rooms linked to the relevant area. Update connected apps for all suggestions.

**My data** can copy your layout, portion samples, models, work list, stock and projects between devices. Compare copies, save a selected list to your account and download it on another device in the same installation. Reopen the list. Transfers are manual and replace the entire selected copy.

## Safer changes

Enable automatic sync separately on each device and for each of the five lists. This shares the entire list through your account while open. Checks run on changes, reconnection and every 30 seconds in a visible tab. Conflicts preserve both copies. Choose one in **✨ → My data** and reopen the list. Layout transfers remain manual.

**Undo** restores the last local copy. Repair keeps the damaged copy locally and restores the previous list or an empty list. Repair disables sync.

Before a shared restore, a separate verified copy of current app data is saved in the installation. It is replaced at the next restore and does not rotate weekly copies. Local browser lists are outside the app backup.

## Suggestions for you

Print check highlights low stock from at least three recorded prints per spool, frequent failures and cheaper spools of the same material. Verify profile and compatibility.

Choose **Show first** or **Hide category** in the planner. Preferences are stored locally per user and can be reset. Suggestions use no external AI and send no notifications.

## Customize the planner

Open **Get started → Try demo** to practice with fictional data. Close the demo to return. **Beginner** collapses most sections and **Expert** opens all of them. Use ☆ next to a section to add a shortcut. Large text, high contrast and shortcuts are remembered for your account in this browser.

### Transfer your view

Under **Get started → Transfer or reset view**, download shortcuts, mode, text size and contrast as JSON. Load the file in the same app on another device. No lists or user IDs are included. Undo a transfer or reset while the planner is open.

## Planner and personal data

Optionally sync your view and family profiles across devices on your account. Nicknames, interests and tastes are shared across Mate apps for the same user. List drafts stay in the browser. Under **Local backup**, export or restore an individual list. The file contains private text. Restoring turns off sync for that list.

Under **Cost per successful print**, adjust material price, duration, power, electricity price, wear and failure rate. The estimate assumes a failed print costs as much as a successful one.
