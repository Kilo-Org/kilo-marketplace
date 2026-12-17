---
name: dojazdomat
description: >-
  Answer questions about renting a flat in Warsaw or Kraków against commute
  time, using the Dojazdomat MCP tools: where rent is low within N minutes of a
  workplace, which neighborhood suits two people with two workplaces, how
  neighborhoods compare, current rental ads near a point, the rent trend, and
  which office suits a team given the employees' postcodes. Use when the user
  asks where to live or rent in Warsaw or Kraków, how long a commute takes
  there, what rent costs in a neighborhood there, or where a company in either
  city should rent an office. Warsaw and Kraków only.
metadata:
  category: data
  author: MikolajSapek
  source:
    repository: 'https://github.com/MikolajSapek/dojazdomat-mcp'
    path: skills/dojazdomat
    license_path: LICENSE
    ref: v1.8.0
    commit: 34a1ef782edda7c8127bb9ed5ce8b5c259678321
---

# Dojazdomat: commute time versus rent in Warsaw and Kraków

Dojazdomat joins door-to-door commute times with asking rents from Polish rental portals. All
tools come from the `dojazdomat` MCP server (`https://dojazdomat.pl/mcp`). Every tool is
read-only and needs no account.

## When to use it

- Where to rent in Warsaw or Kraków for a given workplace, budget or commute limit.
- Commute minutes between two points in one of the two cities: public transport, bike, walk or car.
- Rent level, rent range or rent trend of a neighborhood, a district or the city.
- Links to current rental ads near a point.
- Which office to rent for a team, from the employees' postcodes.

Do not use it for other cities, for flats for sale, or for prices of signed leases: the data
holds asking rents in Warsaw (lat 51.98 to 52.48, lon 20.62 to 21.48) and Kraków (lat 49.92 to
50.15, lon 19.76 to 20.24). If the tools are
not available, say that the Dojazdomat server is not connected instead of guessing numbers.

## Tool flow

0. **City.** Every tool takes an optional `city`: `warszawa` (the default) or `krakow`. Set it
   from the place the user names and pass the same value in every call of one answer. Names,
   coordinates and neighborhoods belong to the chosen city; a point outside its area is
   rejected, so never mix cities in one call. Ask which city when it is unclear.
1. **Locate.** Call `find_place` with the workplace, stop or neighborhood name. Use the
   returned lat/lon in every later call. Never invent coordinates.
2. **Rank or compare.** Pick the tool that matches the question:
   - `rank_neighborhoods`: one workplace. Optional `mode`, `max_commute_min`, `max_rent`,
     `rooms`, `sort`. Returns median rent, commute minutes, value score, monthly cost and a
     Pareto flag (no neighborhood is both faster and cheaper).
   - `rank_for_two`: two people, two workplaces, each with their own mode.
   - `compare_neighborhoods`: 2 to 4 named neighborhoods side by side.
   - `reachable_neighborhoods`: every neighborhood within N minutes of a point, also those
     with too few ads for a price.
   - `commute_time`: minutes for one home and one workplace.
3. **Drill down.** Around the neighborhood the user picks:
   - `rent_stats`: number of ads, median, p25 and p75 within a radius of a point.
   - `list_offers`: links to single rental ads near a point, cheapest first.
   - `rent_trend`: median asking rent per day for the city, a district or a neighborhood.
4. **Offices.** `rank_office_locations` takes one postcode per employee (form NN-NNN) and
   ranks sample offices from finne.pl by the team's commute. Pass `city` and only postcodes of
   that city: a code outside its area is reported as unknown or outside the grid, not ranked.
5. **Dates and caveats.** Call `dataset_info` once when you quote numbers, and give the date
   of the data in the answer.
6. **Map, only on request.** After the recommendation, ask whether to open the map. If the
   user says yes, call `show_map` with the same tool name and arguments you used before. It
   draws the result and returns no new data. `map_layers` is called by the map view itself,
   never by you.

## Rules for the answer

- **The 20-listing rule.** A median is published only from a group of at least 20 ads, and
  the p25 to p75 range from at least 10. When a result says `suppressed` or a median is
  null, say there are too few ads, then widen the radius or relax the filters. Never
  estimate the missing number.
- **Asking prices.** Rents are monthly asking prices in PLN, not signed leases. They include
  the administrative fee (czynsz administracyjny) only where the ad states it.
- **Commute direction.** Minutes always run from home to the workplace. Public transport
  means door to door on a weekday between 7 and 9, walking included.
- **Ads.** `list_offers` returns price, rooms, area, neighborhood, portal and a link. Ask the
  user to open the link to confirm the ad is still live. The server never returns the
  coordinates of an ad or a seller's phone number, so do not offer them.
- **Postcodes.** Send only the postcodes the user gave. Do not add names or addresses.
- **Language.** Answer in the user's language. Tool output is in English with Polish place
  names; keep the place names as they are.
- **Source.** Name Dojazdomat as the source and link `https://dojazdomat.pl` for the map.

## Example

"Where can I rent a two-room flat within 30 minutes of Rondo ONZ?"

1. `find_place` with query `Rondo ONZ`, then read the lat/lon of the stop.
2. `rank_neighborhoods` with that office location, `max_commute_min` 30, `rooms` 2.
3. Present the top neighborhoods: median rent, commute minutes, number of ads.
4. When the user picks one, `list_offers` around its lat/lon with `rooms` 2.
5. `dataset_info` for the data date, stated in the answer.

For Kraków, the same flow with `city` set to `krakow`: "Where can I rent cheaply within 25
minutes of Rondo Mogilskie?" starts with `find_place` (`query` `Rondo Mogilskie`, `city`
`krakow`).
