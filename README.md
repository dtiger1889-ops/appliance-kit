# Appliance Kit

Take a photo of the sticker on your appliance (the one with the model and serial number) and get back:

- what it is and how old it is
- whether it's been recalled in the US
- the official owner's manual, as the original PDF and as searchable text
- a short, plain guide to looking after it, with a marked-up picture showing exactly where to clean
- if you want, a record of when you got it, what you paid, the receipt and any home warranty

Everything lands in one folder you can keep.

![A kit's printable page: the label facts, the build date, the recall check and a marked-up care guide](assets/briefing-page.png)

This repo supplies an agent skill with Python helpers, rather than a standalone appliance app. Install the supplied skill using one of the routes below. A successful run produces a kit folder or download; missing facts and files are listed explicitly. Image reading, web research and script execution must be available in the agent you choose.

## Set it up

### If you use Claude (claude.ai or the Claude app)

Anthropic's help page lists skills on every plan, including Free. Workspace policy can still turn them off.

1. Download **appliance-kit.zip** from the [latest release](../../releases/latest). Don't unzip it.
2. Open Claude in a web browser at [claude.ai](https://claude.ai) and sign in.
3. Go to **Settings > Capabilities** and turn on **Code execution and file creation** (called **Create and edit files** in newer versions of the settings page).
4. Go to **Customize > Skills**, tap **+**, then **+ Create skill**, then **Upload a skill**. Choose the **appliance-kit.zip** file you downloaded.
5. Start a new chat. Take a photo of the sticker and send it with a message like:

   > Here's the label on my dishwasher. Make me an appliance kit.

One thing to know: depending on your account's settings, Claude may not be allowed to download files from manufacturers' websites inside a chat. If it can't, it finds the manual and sends you the link instead. Tap the link, save the PDF, and send the PDF back in the same chat; Claude then adds it to your kit with a searchable version. Either way, at the end Claude gives you the whole folder as one download.

On a Team or Enterprise plan, an owner has to allow skills first (Organization settings > Plugins & skills).

### If you use ChatGPT

OpenAI's [help page](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) lists skills for ChatGPT Business, Enterprise, Healthcare and Edu workspaces only. If you're on another plan, skip to "Without the skill" below.

On one of those workspaces:

1. Download **appliance-kit.zip** from the [latest release](../../releases/latest).
2. In ChatGPT, open the sidebar and choose **Plugins**, then the **Skills** tab.
3. Choose **Add**, then **Upload from your computer**, and pick the ZIP.
4. ChatGPT scans the skill before you can use it. Usually it's ready right away. If it says **Needs Review**, read what it shows and confirm. If it says **Blocked**, it can't be used, so ask your admin.
5. Start a new chat. Take a photo of the sticker and send it with a message like:

   > Here's the label on my dishwasher. Make me an appliance kit.

Your workspace admin may need to turn on skill uploading for you first. The full kit needs image reading, web research, Python and file creation in that chat. If any is missing, you get the narrower result below.

### Without the skill (any chatbot)

With image reading and web research available, you can still get most of it. Send the photo with this message:

> Read the model and serial number from this appliance label and repeat them back to me. Tell me how old it is from the serial number, check cpsc.gov for any recall of this model, find the official owner's manual PDF and give me the link, and write me a short, plain guide to the routine cleaning the manual recommends, with the manual page for each step.

You won't get the folder, the converted manual or the marked-up picture this way: it gives facts, links and care guidance, without running the kit-building scripts.

## If you use Claude Code or Codex

The skill is the folder `skill/appliance-kit/`. It needs Python 3.9 or newer with `pymupdf` and `Pillow`:

```
pip install -r skill/appliance-kit/requirements.txt
```

- **Claude Code:** copy or link `skill/appliance-kit` to `~/.claude/skills/appliance-kit`.
- **Codex:** copy or link it to `~/.agents/skills/appliance-kit`.

Then give it a photo: "Make an appliance kit from label.jpg". Kits go to `~/Documents/Appliances/<Brand Type Model>/` (set `APPLIANCE_KIT_ROOT` to change that), with an `index.md` listing every appliance.

## What's in a kit

```
Appliances/
  index.md                       every appliance you've added
  GE Dishwasher GSD5560G00SS/
    briefing.md                  the plain guide
    briefing.html, briefing.pdf  one page to print and stick inside a cupboard
    kit.json                     every fact, with where it came from
    label/                       your photos
    manual/                      the original PDF, manual.md and page pictures
    diagrams/                    the parts diagram and the marked-up care guide
    records/                     a photo of the receipt, if you send one
```

## Use your finished kit

1. Open `briefing.md` first. It has the appliance details, age, recall result, care steps and any ownership records you supplied. Check the model and serial number against your sticker.
2. For a page to keep by the appliance, open and print `briefing.pdf`. If the PDF could not be made, open `briefing.html` in a browser and print that. Ownership records appear only in `briefing.md`, so use that file when looking for a receipt or purchase details.
3. For the full instructions, open the original PDF in `manual/`. Use `manual.md` to search the converted text. Each care step in the briefing names a manual page or another source you can check.

If something can't be found (a blurry photo, a brand whose dates aren't decoded, a manual that isn't online), you still get the folder, with a **Missing** list saying what's absent and the one thing to try. If the manual is linked rather than saved, download it from that link and send the PDF back in the same chat. Ask the assistant to add it to the kit and refresh the briefing.

Read the recall result as a lookup result: "no US recall found for this model" does not mean the appliance is safe. If a recall covers your appliance, its hazard and next steps lead the briefing. If coverage is unclear, the result needs checking against the recall notice.

## Why keep the receipt with the kit

If a fire, a flood or a break-in ever means an insurance claim, the insurer will ask what you owned and what it was worth. That's a hard question to answer from memory on a bad day. A home inventory answers it: the Texas Department of Insurance suggests photos of each room and the serial numbers of appliances and electronics ([its home inventory tips](https://www.tdi.texas.gov/tips/home-inventory.html)), and a receipt adds what you paid and when. The kit already holds the label photos and the serial number, so a few more facts finish the record.

Tell the assistant, in the same chat or later, any of these and it adds an **Ownership records** section to the briefing:

- when and where you got it, and what you paid
- a photo of the receipt (it's saved in `records/`), or where the receipt lives, like "the order email from the store"
- whether you have a home warranty plan, and its name and phone number

None of it is required. If the appliance came with your home, or you just don't know, say so: that is a complete answer, and the kit won't ask again or list it as missing. A receipt for a new appliance also helps with the maker's warranty, which usually runs from the day it was first bought new, not the day it was built (your manual gives the exact terms).

The same page suggests keeping the inventory away from home, with family or in cloud storage, so keep a copy of the folder there too.

## What it covers, and what it doesn't

- Build dates from serial numbers for GE, Whirlpool (with Maytag, KitchenAid, Amana and Jenn-Air), Frigidaire and Electrolux, LG, and Bosch (with Thermador and Gaggenau). Samsung and other brands say "not decoded" rather than guess.
- Recalls come from the US Consumer Product Safety Commission only.
- Care means owner care: cleaning filters, screens, gaskets and vents. It never tells you to open panels or touch wiring, gas or water lines; for those it says to call for service.
- No manuals or diagrams are included in this repository. The skill fetches them from the maker and parts sites when you run it.

## Help

For setup questions or missing kit output, [open an issue](https://github.com/dtiger1889-ops/appliance-kit/issues) with the agent/runtime and a redacted error description. Keep appliance serial numbers and label photos private unless you choose to share them.

## For developers

```
pip install pytest pymupdf Pillow
python -m pytest tests           # APPLIANCE_KIT_NETWORK=1 adds the live recall lookup
python tools/package.py          # builds dist/appliance-kit.zip for the release
```
