<p align="center"><img src="docs/itch%E9%A1%B5%E9%9D%A2%E7%B4%A0%E6%9D%90/banner_960.png" alt="Shift Knight" width="720"></p>

# Shift Knight

A [GitHub Game Off 2026](https://github.blog/open-source/gaming/game-off-2026-the-theme-is-shift/) entry. Theme: **SHIFT**.

**▶ Play it in your browser: [4567jacky.itch.io/shift-knight](https://4567jacky.itch.io/shift-knight)** (desktop, keyboard + mouse)

The knight never stops running. You only steer — and **Shift is your one and only button**.

<p align="center"><img src="docs/itch%E6%88%AA%E5%9B%BE/01_%E7%AC%AC%E4%B8%80%E5%85%B3_%E8%80%81%E9%BC%A0%E6%A8%AA%E7%A9%BF.png" alt="A swarm of clockwork rats crossing the foggy dungeon of level 1" width="720"></p>

## How to play

| Input | What it does |
|---|---|
| Mouse or WASD | Steer. The knight always runs forward. |
| **Hold Shift** | Shift up: run faster and hit harder, but the boiler on your back heats up. |
| **Tap Shift** | Shift down and let it cool. |
| Esc | Pause |

Push the boiler too far and you **overheat and explode** — which hurts you, and everything around you. Riding the edge of overheating is where the fun is.

## Theme: SHIFT

One button, read three ways: you **shift gears** (up to five, plus a zero gear from a mech mod), your playstyle **shifts** with each gear (slashes at low gears, long thrusts and shockwaves at high gears), and the **Shift key** is the only button you press.

## What's in it

- **A tutorial village** with training dummies and an optional yard for practising the three special skills.
- **Two levels, two bosses**
  - *The Underworks* — a dark dungeon of acid pools and drifting fog that reacts to everything moving through it. Boss: **the Sludge Serpent**, which bursts out of the ground, circles the arena and spits acid that pools and gives off poison gas.
  - *The Forge* — steel platforms over a lake of molten iron, with steam traps, fabricators that cast Iron Men, and floors that sink. Boss: **MK II**, a walking war machine in three phases.
- **Upgrades on every level-up** — core stats, three boiler routes (Gearbox, Cooler, Blast) and three mech mods with their own inputs: **Rocket Dash** (hold Shift when hot), **Zero Gear** (tap Shift in gear 1) and **Chain Slash** (hold Shift with foes ahead).
- **Endless mode** after you clear a level, and an **online leaderboard** per level and mode.
- Hand-tuned pixel art lighting: lights, shadows and a ground fog simulated as a small fluid.

## Run it locally

Needs Node.js 20.19 or newer.

```
npm install
npm run dev     # http://localhost:5173
npm test        # rules tests
npm run pack    # web build zip in builds/
```

Built with Phaser 3, TypeScript and Vite. Game rules (shifting, heat, upgrades, spawning, boss patterns, fog) are plain TypeScript in `src/rules/` with Vitest tests; tuning numbers live in `src/data/`.

## AI disclosure

This game was made with AI assistance: the code, the pixel art, the music, the sound effects and the voice lines were all produced with AI tools, then directed, selected and edited by the developer. Game design, tuning and playtesting are by the developer.

## License

- **Code** — MIT, see [`LICENSE`](LICENSE).
- **Art, animation, comics, music, sound effects and voice** — © 2026 Zhen Li, all rights reserved. Not covered by the MIT license; see [`ASSETS-LICENSE.md`](ASSETS-LICENSE.md).
- **Fonts** — Alagard by Hewett Tsoi and m5x7 by Daniel Linssen, used under their authors' terms; see [`public/assets/fonts/CREDITS.txt`](public/assets/fonts/CREDITS.txt).
