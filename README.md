# Pokémon GO daily hundo CP

`hundo.json` holds today's featured Pokémon GO catch (Community Day, Raid Day, Spotlight Hour or Raid Hour, otherwise the current 5-star raid boss) with its 100% IV CP at level 20 and weather-boosted level 25.

A GitHub Action rebuilds it every day at 09:17 UTC.

Raw URL for iPhone Shortcuts:
https://raw.githubusercontent.com/joeufl/pokemongo/main/hundo.json

Keys: `pokemon`, `cp_l20`, `cp_l25_boosted`, `event`, `date`, `all` (every featured Pokémon), and `summary` (one ready-to-show line per Pokémon).

Sources: event data from Leek Duck via ScrapedDuck; base stats and CP multipliers from the PvPoke game master.
CP = floor((Atk+15) · √(Def+15) · √(Sta+15) · CPM² / 10).
