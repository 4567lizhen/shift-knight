# Shift Knight

A [GitHub Game Off 2026](https://github.blog/open-source/gaming/game-off-2026-the-theme-is-shift/) entry. Theme: **SHIFT**.

A top-down pixel-art horde action game. The knight never stops running — you only steer, and **Shift is your only button**: hold it to shift up, tap it to shift down. Higher gears run faster and hit harder, but the boiler heats up; push it too far and you overheat and explode.

## Run it locally

Needs Node.js 20.19 or newer.

```
npm install
npm run dev     # http://localhost:5173
npm test        # rules tests
npm run pack    # web build zip in builds/
```

Built with Phaser 3, TypeScript and Vite.

## License

- **Code** — MIT, see [`LICENSE`](LICENSE).
- **Art, animation, comics, music, sound effects and voice** — © 2026 Zhen Li, all rights reserved. Not covered by the MIT license; see [`ASSETS-LICENSE.md`](ASSETS-LICENSE.md).
- **Fonts** — Alagard by Hewett Tsoi and m5x7 by Daniel Linssen, used under their authors' terms; see [`public/assets/fonts/CREDITS.txt`](public/assets/fonts/CREDITS.txt).
