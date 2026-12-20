# Operation Sandstorm 1.8.3 - a new mission for IGI 2: Covert Strike

Download the release zip, extract it, run `Setup.exe`, pick your IGI 2 folder, Install. Sandstorm comes FIRST in the mission list
and is the only mission that is unlocked from the start; your original missions, other missions and savegames stay as they are.
This repository is the source; it contains no game files.

## Works with
Setup looks at your game folder and picks the right way to install by itself:
- GOG IGI 2 (also with the widescreen patch), any game language
- LAA / no-CD exes of the same build
- MPA / community 1.3 exes
- our own older releases and betas (Third Warhead, the Sandstorm betas, v1.0 - v1.6): upgraded in place, nothing to uninstall first
- Neonix 2024 / 1.3
- Neonix 1.4 (installed as a plugin, `igi2.exe` is not touched)

Neonix is NOT included: get it from its own page. Setup checks everything before it changes anything; a game it cannot handle is
refused with the reason and what to do. Every file it changes is backed up first.

## Before you run Setup
- Extract the whole zip first (Setup.exe and Sandstorm.dat must be in the same folder).
- If Windows says the file is blocked: right-click the zip > Properties > Unblock, then extract again.
- Game in Program Files? Right-click Setup.exe > Run as administrator, or move the game folder (for example to C:\Games).
- If something goes wrong, Setup names the step and writes `%TEMP%\Sandstorm_Setup.log` - send that file to 1QDeath (Discord).

## Resolution and frame rate (GOG / Neonix 2024 bases)
- Options > Graphics: 16 sizes, applied at the next start. Or `dgVoodoo.conf` `[DirectX]` `Resolution = h:1920, v:1080`.
- Frame rate: capped at 60 by default. For more, change `FPSLimit` in `dgVoodoo.conf` `[GeneralExt]` (0 = no cap), or use `dgVoodooCpl.exe`.
- On Neonix 1.4 the display stays as Neonix set it up.

## Uninstall
Windows Settings > Apps > Operation Sandstorm. Every file Setup changed comes back (igi2.exe included); files changed by someone
else since the install are left alone and reported.

## Known issues
- In the ending cutscene, enemies may snap between animations.

## Source layout
`installer/` the tiny ASI loader; `release/` the release tooling; `builder/` the mission builder.
Not published: the v1.8 Setup.exe source and the Neonix 1.4 compatibility part (the Sandstorm plugin and its checks).

## Credits
Made by 1QDeath - Discord: 1QDeath - github.com/1QDeath. IGI 2: Covert Strike (c) Innerloop Studios / Codemasters. dgVoodoo 2 by Dege.
Neonix by its own author (not included, not modified).

## Licence
See `LICENSE`.
