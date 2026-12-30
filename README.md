# Ironwater

An original strategy game for 2 to 4 players about building industry in a flooded river delta. Play in the browser with friends, with bots, or with both.

![A game in the Rail era](docs/screenshots/4-rail-laptop.png)

## Start it

You need Python 3.10 or newer. Nothing else has to be installed by hand.

1. Unzip the folder and open a terminal inside it.
2. Run `python run.py` (on a Mac or Linux it may be `python3 run.py`).

The first start takes a few minutes, because it downloads some Python packages into a folder called `.venv` and compiles the game engine. If your computer has no C++ compiler, it downloads a small one into the same folder. After that it starts in a few seconds and opens your browser.

New to the game? Press "Learn by playing".

If port 8000 is taken, use `python run.py --port 8001`. To remove everything the game installed, delete the folder.

## Play with friends

On the same Wi-Fi, friends can open the second address that `run.py` prints.

For friends anywhere else, use a free Cloudflare quick tunnel. It needs no account and no card.

1. Install `cloudflared` from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ (on Windows: `winget install --id Cloudflare.cloudflared`, on a Mac: `brew install cloudflared`).
2. Keep `python run.py` running. In a second terminal run `cloudflared tunnel --url http://localhost:8000`.
3. It prints an address ending in `trycloudflare.com`. Open that address yourself, create a room there, and press "Copy invite link".

The address works while both windows stay open and changes each time. Anyone who has it can reach your game server, so share it only with people you want to play with. This step has not been tested by us, because the machine the game was built on could not reach Cloudflare.

## Host it on the same VM as VANTA

VANTA's Caddy already holds ports 80 and 443, so this adds Ironwater to it:

    sudo bash setup-beside-vanta.sh

It prints a permanent address such as `https://ironwater.<vm-ip>.sslip.io`. Run it again after `git pull`, and after every VANTA rebuild. Saved games are kept in a Docker volume.

## In a room

- The person who makes the room chooses the number of players, puts bots in seats and can set a turn timer.
- A page refresh or a dropped connection does not lose your seat. After 45 seconds away a bot plays for you, and you get the seat back when you return.
- You can undo until you end your turn.
- Games save themselves. If the server restarts, open the same room link again.
- After the game you can watch a replay, save it to a file, and see each player's biggest missed chances.

## The bots

| Level | How it thinks |
| --- | --- |
| Easy | One action at a time, with some misjudgements |
| Medium | Plans both actions of its turn |
| Hard | Plays the game forward hundreds of times before each move |
| Master | Hard, plus a neural network trained on thousands of its own games |

Bots see only what a person in their seat would see. How strong each one is, with the numbers behind it, is in `docs/STRENGTH.md`.

## For developers

| Folder | What is in it |
| --- | --- |
| `data/` | Every number in the game. Edit these to change the balance |
| `engine/` | The rules in C++20, with Python bindings |
| `bots/` | The bots, their tuned weights and presets |
| `server/` | FastAPI and WebSockets |
| `web/` | React client. The built copy in `web/dist` is what the server sends |
| `tools/` | Arena, balance report, weight tuning, Master training |
| `tests/` | Run with `python -m pytest tests` |

`CLAUDE.md` lists all commands. The rules are in `docs/RULES.md` and design choices in `docs/DECISIONS.md`.
