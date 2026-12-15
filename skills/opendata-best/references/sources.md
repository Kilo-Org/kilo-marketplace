# Sources by vertical

Snapshot of 240 sources available through `https://ai.opendata.best/mcp`, generated
from the live catalog on 2026-12-15. The catalog changes; `search_sources` with a site or
category word is the current source of truth. Use the slug in `describe_source` and
`run_extraction`. Prices are per delivered row; `max rows` is the most one job returns.

## Ecommerce and marketplaces (45)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `alibaba-1688-com` | 1688 Global Wholesale and Suppliers | products, search, suppliers | $0.005 | 10 | 1688 Global wholesale product search, rankings, offer details and supplier profiles in English with USD pricing, one row per entity. |
| `aliexpress-com` | AliExpress Products Prices SKUs and Reviews | products, reviews, search | $0.005 | 20 | AliExpress products by keyword or id with prices, ratings, store and shipping, every SKU's price and stock, and buyer reviews, in your ship-to country and currency. Independent data API, not affiliated with AliExpress. |
| `allegro-pl` | Allegro Products Prices and Sellers | offers, search, sellers | $0.005 | 20 | Allegro and Allegro Lokalnie product offers, prices, sellers, categories and EAN matches across Poland, Czechia, Slovakia and Hungary, one row per entity. |
| `amazon-com` | Amazon Products Search and Best Sellers | products, search | $0.005 | 10 | Amazon product search, ASIN details, offers, Best Sellers, New Releases and Movers across 23 marketplaces, one row per entity. |
| `asos-com` | ASOS Fashion Products Prices and Stock | products, search | $0.005 | 20 | ASOS fashion products, prices, size stock availability, categories and reviews across regional storefronts, one row per entity. |
| `bestbuy-com` | Best Buy Products Prices and Reviews | products, search, stores | $0.005 | 20 | Best Buy US and Canada products by search or SKU with prices, discounts, ratings and specs, plus reviews, Q&A, pickup availability and store locations. Independent data API, not affiliated with Best Buy. |
| `cdiscount-com` | Cdiscount France Products and Offers | products, search, sellers | $0.005 | 20 | Cdiscount France products, prices, ratings, categories, marketplace sellers and optional offers, one row per entity. |
| `christies-com` | Christie's Auction Lots Results and Calendar | auctions, calendar, lots | $0.005 | 20 | Christie's sales and lots by link or id: estimates, prices realised, current bids, lot details and provenance, plus the upcoming auction calendar by month. Independent data API, not affiliated with Christie's. |
| `costco-com` | Costco Products Prices and Warehouses | products, search, warehouses | $0.005 | 10 | Costco products, prices, ratings, categories, reviews and warehouse locations across 8 markets, one row per entity. |
| `coupang-com` | Coupang Korea Products and Sellers | products, search, sellers | $0.005 | 10 | Coupang Korea product offers, KRW prices, ratings, delivery badges, seller profiles and reviews, one row per entity. |
| `dealcatcher-com` | DealCatcher Deals Coupons and Store Offers | feeds, search, stores | $0.005 | 20 | DealCatcher deals and coupons from its trending, newest and top lists, by search or by store: price, discount, code, expiry and store, with store profiles. Independent data API, not affiliated with DealCatcher. |
| `dhgate-com` | DHgate Wholesale Products and Sellers | products, search, stores | $0.005 | 10 | DHgate wholesale products, MOQs, prices, categories and seller store profiles, one row per entity. |
| `ebay-com` | eBay Global Listings Prices and Sellers | search, sellers | $0.005 | 10 | Live eBay listings, prices, conditions, shipping and seller details across 17 country marketplaces, one row per listing. |
| `etsy-com` | Etsy Listings Shops and Reviews | listings, search, shops | $0.005 | 10 | Etsy product listings, shops, categories, featured hubs and public reviews across ship-to markets, one row per entity. |
| `faire-com` | Faire Wholesale Brands and Products | brands, products, search | $0.005 | 10 | Guest-visible Faire wholesale products, brands, variants and categories across supported markets, one row per entity. |
| `globalsources-com` | Global Sources B2B Products and Suppliers | products, search, suppliers | $0.005 | 10 | Global Sources wholesale products, suppliers, trade-show exhibitors and pricing, one row per entity. |
| `goofish-com` | Goofish Xianyu Second-Hand Items and Feeds | channels, items, keywords | $0.005 | 20 | Goofish (Xianyu) second-hand items by id or link with price, description, SKUs, images and want counts, channel feeds, and live listing counts for search keywords. Independent data API, not affiliated with Goofish (Xianyu). |
| `govdeals-com` | GovDeals Surplus Auctions and Sold Prices | assets, search, sold | $0.005 | 20 | GovDeals government surplus lots by search or category: current bid, bids, end time, location and seller agency, recently sold lots with winning prices. Independent data API, not affiliated with GovDeals. |
| `hibid-com` | HiBid Auction Lots Bids and Auctions | auctions, lot, lots | $0.005 | 20 | HiBid online auction lots and auctions by keyword or lot link: current bid, bid count, end time, auctioneer and location, with ZIP radius filters. Independent data API, not affiliated with HiBid. |
| `homedepot-com` | Home Depot Products Prices and Stock | products, search | $0.005 | 10 | Home Depot Canada, Mexico and US products by search or id: price, rating, brand, model and availability, with optional reviews, customer questions and per-store stock rows. Independent data API, not affiliated with The Home Depot. |
| `ikea-com` | IKEA Products Prices Store Stock and Stores | products, search, stores | $0.005 | 20 | IKEA products by search or item number in up to 20 countries: price, rating, measurements and stock, store stock and aisle locations, and store details. Independent data API, not affiliated with IKEA. |
| `jd-com` | JD.com Products and Hot Search Words | hot-words, products | $0.005 | 20 | JD.com products by SKU or link: title, brand, shop, price as JD shows it, stock state and specs, with sibling SKUs, plus JD's hot search words. Independent data API, not affiliated with JD.com. |
| `kickstarter-com` | Kickstarter Projects Funding and Rewards | projects, search | $0.005 | 20 | Kickstarter projects by keyword, category or link: goal, pledged, backers, state, deadline, creator and location, with optional reward tiers, FAQs and creator updates. Independent data API, not affiliated with Kickstarter. |
| `lazada-com` | Lazada Southeast Asia Products and Shops | search, shops | $0.005 | 20 | Lazada products, prices, ratings, reviews and seller catalogs across Singapore, Malaysia, Philippines, Thailand, Vietnam and Indonesia, one row per entity. |
| `leboncoin-fr` | Leboncoin France Classified Ads and Prices | ads, search | $0.005 | 10 | Leboncoin classified ads in France by search or ad link: price, category, attributes, city and department, photos and date. Private sellers' names and contacts are left out. Independent data API, not affiliated with Leboncoin. |
| `mercadolibre-com` | Mercado Libre Latin America Stores and Catalog | catalog, stores | $0.005 | 10 | Mercado Libre and Mercado Livre official stores, storefronts, seller profiles, landings and categories across 18 Latin American markets, one row per entity. |
| `mercari-com` | Mercari Japan Listings and Sellers | items, search, sellers | $0.005 | 10 | Mercari Japan listings, JPY prices, images, item details, seller profiles, categories and search facets, one row per entity. |
| `monotaro-com` | MonotaRO Japan Industrial MRO Catalog | products, reviews, search | $0.005 | 10 | MonotaRO industrial MRO products, SKUs, public prices, categories, brands and reviews, one row per entity. |
| `nike-com` | Nike Products Prices Sizes and SNKRS Launches | launches, products, search | $0.005 | 20 | Nike products by search, style colour or link in the chosen storefront: price, discount, colours and sizes with stock, plus upcoming SNKRS launches. Independent data API, not affiliated with Nike. |
| `olx-com-br` | OLX Brazil Classifieds Vehicles and Real Estate | details, search, sellers | $0.005 | 20 | Public OLX Brazil ads, vehicle specs, property listings and official-store inventory with BRL prices and locations, one row per entity. |
| `tiktok-shop-com` | Product Prices and Shops Data from TikTok Shop | browse, products, search | $0.005 | 10 | TikTok Shop products by keyword, category, product or shop in 10 storefronts: title, sale and original price, discount, rating, sold count, shop and link. Not affiliated with or endorsed by TikTok. |
| `psauction-com` | PS Auction Sweden Items Bids and Auctions | auctions, lot, lots | $0.005 | 10 | PS Auction (Sweden) online auction items by search or link: current bid, bids, end time, location, seller and terms, plus the auctions open now. Independent data API, not affiliated with PS Auction. |
| `rakuten-com` | Rakuten Japan Products Shops and Rankings | items, search, shops | $0.005 | 20 | Rakuten Ichiba Japan products, JPY prices, shop details, category rankings, taxonomy and reviews, one row per entity. |
| `shein-com` | SHEIN Fashion Products Prices and Categories | products, search | $0.005 | 10 | SHEIN products, prices, images, sizes, colors, ratings and trending collections across regional storefronts, one row per entity. |
| `shopee-com` | Shopee Regional Products Suggestions and Shops | search, shops | $0.005 | 10 | Shopee search suggestions, discover-feed listings, products and shop profiles across 11 regional markets, one row per entity. |
| `shopify-com` | Shopify Store Products Prices and Variants | products, search, stores | $0.005 | 20 | Products of any Shopify store by link, plus product search across Shopify stores: price range, variants, stock, store and rating, by product id too. Independent data API, not affiliated with Shopify. |
| `sothebys-com` | Sotheby's Auction Lots and Results | auctions, lot, lots | $0.005 | 20 | Sotheby's auction lots and sales by keyword or lot link: estimates, bids, sold prices, provenance and literature, with department, artist and estimate filters. Independent data API, not affiliated with Sotheby's. |
| `taobao-com` | Taobao Products Prices Shops and Categories | categories, items, shops | $0.005 | 20 | Taobao products from world.taobao.com by category, product or shop: price, sales, seller and shop ratings, in the market and currency you choose. Independent data API, not affiliated with Taobao. |
| `target-com` | Target Products Prices Reviews and Stores | catalog, products, reviews | $0.005 | 20 | Target.com US product search, prices, availability, reviews, questions, store locations and weekly ad promotions, one row per entity. |
| `temu-com` | Temu Regional Products Prices and Variants | products, search | $0.005 | 20 | Temu product listings, prices, ratings, sold counts, images and SKU variants across regional storefronts, one row per entity. |
| `vinted-com` | Vinted Second-Hand Items Prices and Brands | items, search | $0.005 | 10 | Vinted second-hand items by search or link in 8 European markets: price, brand, size, condition, photos and favourites. Private sellers' contacts are masked. Independent data API, not affiliated with Vinted. |
| `walmart-com` | Walmart Products and Reviews | products, reviews, search | $0.005 | 10 | Walmart products, prices, offers, variants, categories and reviews for the US, Canada and Mexico, one row per entity. |
| `watsons-com` | Watsons Asia Pacific Products and Reviews | products, search, stores | $0.005 | 20 | Watsons products, guest prices, reviews, categories, brands and physical store directories across 9 APAC and Turkey markets, one row per entity. |
| `whatnot-com` | Whatnot Listings Prices and Live Shows | listings, search, shows | $0.005 | 20 | Whatnot live-shopping product search with prices, auction or buy-it-now format and seller, full listings by id, and live show details with viewers and start time. Independent data API, not affiliated with Whatnot. |
| `auctions-yahoo-co-jp` | Yahoo Auctions Japan Listings and Sold Prices | items, prices, search | $0.005 | 20 | Yahoo! Auctions Japan listings by keyword or auction id: current and sold prices, bids, condition, shipping and seller, plus price estimates from recent sales. Independent data API, not affiliated with Yahoo! JAPAN. |

## Travel and stays (16)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `agoda-com` | Agoda Hotels Prices Rooms and Reviews Data | search | $0.005 | 20 | Agoda hotel listings, nightly prices, ratings, addresses, rooms and optional guest reviews worldwide, one row per entity. |
| `airbnb-com` | Airbnb Stays Listings Prices and Reviews Data | search | $0.005 | 20 | Airbnb vacation rentals, nightly prices, ratings, amenities, host profiles and photos across country storefronts, one row per entity. |
| `booking-com` | Booking.com Hotels Prices and Availability Data | search | $0.005 | 20 | Booking.com worldwide hotel and property listings with stay prices, review scores and property details, one row per entity. |
| `despegar-com` | Despegar Latin America Hotels and Reviews Data | search | $0.005 | 10 | Despegar hotel listings, hotel details, guest reviews and destination suggestions across Latin America, one row per entity. |
| `expedia-com` | Expedia Hotels Flights Cars and Activities Data | search | $0.005 | 10 | Expedia hotel stays, flights, rental cars, vacation packages and activities across regional Expedia domains, one row per entity. |
| `furnishedfinder-com` | Furnished Finder Rentals Prices and Availability | listings, search | $0.005 | 20 | Furnished Finder mid-term rentals by US city or listing link: monthly rent, fees, bedrooms, availability, amenities and location, with full property details. Independent data API, not affiliated with Furnished Finder. |
| `google-hotels` | Google Hotels Prices Ratings and Booking Offers | hotels, search | $0.005 | 20 | Hotels listed on Google Hotels by place or name: nightly prices for your dates, star class, rating, reviews count and amenities, with booking-site offers. Independent data API, not affiliated with Google. |
| `hertz-com` | Hertz Car Rental Rates Locations and Used Cars | locations, rates, used-cars | $0.005 | 10 | Hertz rental rates by airport or station for your dates: every car class with total and daily prices, plus location details and Hertz Car Sales used cars. Independent data API, not affiliated with Hertz. |
| `hostelworld-com` | Hostelworld Hostels Prices Rooms and Reviews | cities, properties | $0.005 | 20 | Hostelworld hostels and budget stays by city or property: prices for your dates, ratings, facilities and location, with room rates, price calendar and reviews. Independent data API, not affiliated with Hostelworld. |
| `kayak-com` | KAYAK Hotel Prices Ratings and Deals | hotels, suggest | $0.005 | 10 | KAYAK hotel search by place or hotel name: nightly and total prices for your dates, star class, guest rating, location and booking-site offers, in 40+ KAYAK markets. Independent data API, not affiliated with KAYAK. |
| `skyscanner-net` | Skyscanner Flights Hotels and Travel Deals Data | search | $0.005 | 10 | Public Skyscanner flight fares, airlines, stops, destination route deals and hotel listings, one row per entity. |
| `traveloka-com` | Traveloka Hotels Flights and Reviews Data | search | $0.005 | 10 | Traveloka hotel rates, rooms, guest reviews and flight offers across Southeast Asian markets, one row per entity. |
| `travelstart-com` | Travelstart Flights Hotels and Buses Data | search | $0.005 | 10 | Travelstart flight fares, airline segments, hotel offers, bus trips and airport suggestions, one row per entity. |
| `trip-com` | Trip.com Hotels Trains and Attractions Data | search | $0.005 | 20 | Trip.com hotel listings, prices, ratings, train routes and attraction offers across regional storefronts, one row per entity. |
| `tripadvisor-com` | Tripadvisor Hotels Restaurants and Attractions Data | search | $0.005 | 20 | Tripadvisor hotel rates, restaurants, things to do and location lookups across global Tripadvisor domains, one row per entity. |
| `vrbo-com` | Vrbo Vacation Rentals Prices and Reviews | properties, search | $0.005 | 20 | Vrbo vacation rentals by place or property id: nightly and total prices, rooms, rating, photos and amenities, with property details, reviews and price quotes. Independent data API, not affiliated with Vrbo. |

## Real estate, app stores and public records (42)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `ninetynine-co-sg` | 99.co Singapore and Indonesia Property | search | $0.005 | 10 | 99.co property listings in Singapore and Indonesia including condos, HDB, landed homes and floor area metrics, one row per entity. |
| `apartments-com` | Apartments.com US Rentals Units and Fees | search | $0.005 | 10 | US Apartments.com rental listings, floorplans, available units, fee schedules, amenities and reviews, one row per entity. |
| `apps-apple-com` | Apple App Store Apps and Reviews | apps, reviews, search | $0.005 | 20 | Apple App Store apps, charts, developer pages, similar-app lists and user reviews across 174 storefronts and all Apple platforms, one row per entity. |
| `auction-com` | Auction.com Foreclosure and Bank-Owned Listings | listing, listings | $0.005 | 20 | Auction.com foreclosure, bank-owned and short-sale property auctions by US city, county or ZIP: address, starting bid, auction date, sale type, occupancy and property facts. Independent data API, not affiliated with Auction.com. |
| `bayut-com` | Bayut MENA Property Sale and Rent | search | $0.005 | 10 | Bayut property listings across UAE, Saudi Arabia, Egypt, Bahrain and Qatar with prices, coordinates and agency data, one row per entity. |
| `booli-se` | Booli Sweden Listings Sold Prices and Agents | search | $0.005 | 10 | Swedish property listings, final sold prices, new construction and broker agencies from Booli.se, one row per entity. |
| `crexi-com` | Crexi Commercial Real Estate Listings | locations, properties, search | $0.005 | 20 | Crexi commercial real estate for sale or lease and public property records by keyword, US place or link, with details, comps and brokers on request. |
| `daft-ie` | Daft.ie Ireland Property Sale and Rent | search | $0.005 | 20 | Irish property listings from Daft.ie for residential sale, rent, sharing, new homes and commercial properties, one row per entity. |
| `dotproperty-com` | Dot Property Southeast Asia Real Estate | search | $0.005 | 10 | Southeast Asian condos, houses, villas and land listings across Thailand, Philippines, Malaysia and Vietnam, one row per entity. |
| `finn-no` | FINN.no Norway Real Estate Listings | search | $0.005 | 10 | Norwegian property listings from FINN.no across homes for sale, rentals, leisure properties and new developments, one row per entity. |
| `funda-nl` | Funda Netherlands Property Listings | search | $0.005 | 5 | Dutch residential and new-build property listings, pricing, energy labels and broker offices from Funda.nl, one row per entity. |
| `play-google-com` | Google Play Apps and Reviews | apps, datasafety, search | $0.005 | 20 | Google Play app details, search results, category top lists, developer pages, data-safety summaries and reviews across many markets, one row per entity. |
| `hepsiemlak-com` | Hepsiemlak Turkey Properties and Projects | search | $0.005 | 20 | Turkish residential, seasonal, office and new-project property listings from Hepsiemlak.com, one row per entity. |
| `idealista-com` | Idealista Spain Italy and Portugal Homes | search | $0.005 | 10 | Southern European real estate listings from Idealista across Spain, Italy and Portugal for sale and rent, one row per entity. |
| `immobiliare-it` | Immobiliare.it Italy Property Listings | search | $0.005 | 10 | Italian homes, apartments, villas and commercial listings for sale and rent from Immobiliare.it, one row per entity. |
| `immobilienscout24-com` | ImmoScout24 Germany Austria and Spain | search | $0.005 | 10 | Real estate listings from ImmoScout24 Germany and Austria plus Spanish partner portals for sale and rent, one row per entity. |
| `jamesedition-com` | JamesEdition Luxury Real Estate and Agents | agents, listings, search | $0.005 | 20 | JamesEdition luxury homes worldwide by place or listing link: price, size, bedrooms, location and agency, with full listing details and agent profiles. Independent data API, not affiliated with JamesEdition. |
| `lottery-results` | Lottery Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Draw results for 30 lottery games in the US, UK, Europe and Australia. |
| `lotto-de-com` | LOTTO.de Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: LOTTO.de. Lottery draw results, one row per entity. |
| `megamillions-com` | Mega Millions Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Mega Millions. Lottery draw results, one row per entity. |
| `metrocuadrado-com` | Metrocuadrado Colombia Real Estate Data | search | $0.005 | 20 | Colombian real estate listings, new projects and agencies from Metrocuadrado.com with price, area and stratum, one row per entity. |
| `naver-com` | Naver Land Korea Property Listings | search | $0.005 | 10 | South Korean apartment complexes, jeonse, monthly rentals and officetels from Naver Land (new.land.naver.com), one row per entity. |
| `opensooq-com` | OpenSooq MENA Real Estate Listings | search | $0.005 | 10 | OpenSooq property sale and rental listings across 20 MENA country markets with prices, locations and seller metadata, one row per entity. |
| `otodom-pl` | Otodom Poland Property Listings Data | search | $0.005 | 20 | Polish property listings from Otodom.pl with prices in PLN, area, rooms, primary/secondary market and agencies, one row per entity. |
| `powerball-com` | Powerball Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Powerball. Lottery draw results, one row per entity. |
| `properati-com-co` | Properati Colombia Property Listings Data | search | $0.005 | 20 | Colombian homes, apartments, lots and offices for sale or rent from Properati.com.co, one row per entity. |
| `propertyfinder-ae` | Property Finder MENA Listings and Insights | search | $0.005 | 20 | Property Finder residential and commercial listings across UAE, Saudi Arabia, Egypt, Bahrain and Qatar, one row per entity. |
| `propertyguru-com` | PropertyGuru Singapore and Malaysia Homes | search | $0.005 | 10 | PropertyGuru sale and rental listings across Singapore, Malaysia and regional portals with pricing and condo attributes, one row per entity. |
| `propwire-com` | Propwire Property Records Owners and Equity | address, properties | $0.005 | 10 | Propwire US property records by city, ZIP or address: owner, estimated value and equity, mortgage, last sale, beds, baths, area and lead tags, with value and equity filters. Independent data API, not affiliated with Propwire. |
| `ealestate-com-au` | Realestate.com.au Australia Property Data | search | $0.005 | 10 | Australian real estate listings from realestate.com.au across sale, rent and sold properties with price and bedroom attributes, one row per entity. |
| `realtor-ca` | Realtor.ca Canadian MLS Property Listings | search | $0.005 | 20 | Canadian MLS homes for sale and rent from Realtor.ca with property attributes, pricing and broker details, one row per entity. |
| `realtor-com` | Realtor.com US Homes Sale and Rent | search | $0.005 | 20 | US Realtor.com homes for sale, rent and recently sold properties by city, ZIP or listing URLs, one row per entity. |
| `rightmove-com` | Rightmove UK Property Sale and Rent | search | $0.005 | 20 | UK residential and commercial properties for sale and rent on Rightmove with floorplans, tenure and agent metadata, one row per entity. |
| `seloger-com` | SeLoger France Property Listings Data | search | $0.005 | 10 | French apartments, houses, land and commercial real estate for sale and rent from SeLoger.com, one row per entity. |
| `suumo-com` | SUUMO Japan Property Listings Data | search | $0.005 | 10 | Japanese apartments, new builds, detached houses and rentals across Japan from SUUMO.jp, one row per entity. |
| `the-lott-com` | The Lott Australia Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: The Lott (Australia). Lottery draw results, one row per entity. |
| `national-lottery-co-uk` | UK National Lottery Results API | lottery | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: The National Lottery (UK). Lottery draw results. |
| `us-permits-licenses` | US Building Permits and Licenses Data | search | $0.005 | 20 | US building permits, contractor and business licenses from 53 official US open-data sources by ZIP code, city or state, one row per entity. |
| `similarweb-com` | Website Traffic, Rankings and App Charts | domains, top-apps, top-sites | $0.005 | 20 | Estimated website traffic for any domain (rank, visits, engagement, sources, countries, keywords), top website rankings, and Google Play and App Store charts. |
| `zillow-com` | Zillow Trulia and HotPads Real Estate | search | $0.005 | 10 | US property listings from Zillow, Trulia and HotPads for sale, rent and sold homes with pricing and Zestimate metrics, one row per entity. |
| `zoopla-co-uk` | Zoopla UK Listings Sold Prices and Agents | search | $0.005 | 10 | Zoopla UK properties for sale, rent, sold house prices, commercial listings and estate agents, one row per entity. |
| `zumper-com` | Zumper US Rentals and Property Listings | search | $0.005 | 20 | US Zumper rental apartments, building fees, neighborhoods and home sale listings by city, one row per entity. |

## Local businesses, services and maps (24)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `allovoisins-com` | AlloVoisins France Local Services Data | search | $0.005 | 20 | French local service providers, ratings, reviews, GPS coordinates and SIRET registry details from AlloVoisins.com, one row per entity. |
| `angi-com` | Angi US Contractors and Cost Guides | search | $0.005 | 10 | Angi contractor listings, ratings, reviews and home project cost guides across US and international markets, one row per entity. |
| `auctiontime-com` | AuctionTime Equipment Auctions and Results | listings, search | $0.005 | 10 | AuctionTime farm, construction and truck auction listings by keyword or id: current bid, end time, make, model, year, hours and location, plus ended results. Independent data API, not affiliated with AuctionTime. |
| `care-com` | Care.com Caregivers Day Care and Jobs | search | $0.005 | 20 | Public caregiver profiles, child care centers, care businesses and jobs from Care.com across US, UK, CA and AU, one row per entity. |
| `clutch-co` | Clutch B2B Agencies and Reviews | companies, directory, recommend | $0.005 | 20 | Clutch.co agency profiles with rating, rates, team size and services, verified client reviews, directory listings and recommended providers by service. |
| `company-registry` | Company Registry Search and Lookup | lookup, search | $0.005 | 20 | Search six official company registries (Corporations Canada, Connecticut, Texas, GLEIF LEI, IRS nonprofits, FDIC banks) by name or ID. One row per record. |
| `crunchbase-com` | Crunchbase Company and Funding Data | lookup, organizations, search | $0.008 | 20 | Crunchbase company profiles with funding rounds, investors, acquisitions, people and news on request, companies by industry or location, and name lookup. |
| `ted-tenders` | EU Public Tenders Search (TED) | search | $0.005 | 20 | Search EU tender notices on TED by keyword, buyer country, CPV code, notice type and date: one row per notice with buyer, deadline, value, winner and links. |
| `europages-com` | Europages B2B Companies and Products | companies, products, search | $0.005 | 20 | Europages B2B suppliers, company profiles, public contacts and products across European markets, one row per entity. |
| `fiverr-com` | Fiverr Gigs Reviews and Sellers | gigs, search | $0.005 | 10 | Public Fiverr gigs, pricing packages, ratings, category listings, gig reviews and seller profiles, one row per entity. |
| `google-maps-scraper` | Google Maps Places and Reviews Data | place, reviews, search | $0.005 | 20 | Google Maps places in 237 countries and territories: addresses, phones, websites, ratings and optional reviews, one row per entity. |
| `homestars-com` | HomeStars Canada Contractors Directory | search | $0.005 | 10 | Canadian home improvement contractors, ratings, available phone numbers and reviews from HomeStars.com, one row per entity. |
| `indiamart-com` | IndiaMART B2B Products and Suppliers | companies, products, search | $0.005 | 20 | IndiaMART product listings, supplier profiles and category directories across India, one row per entity. |
| `ipros-com` | iPROS Japan Industrial Manufacturers and Products | companies, products | $0.005 | 10 | iPROS Japan industrial products, manufacturers, weekly rankings and category trees, one row per entity. |
| `ironplanet-com` | IronPlanet Heavy Equipment Auction Listings | items, search | $0.005 | 20 | IronPlanet and RB Global heavy equipment listings by keyword or platform: price, bids, time left, location and photos, with inspection reports and hammer prices. Independent data API, not affiliated with IronPlanet or RB Global. |
| `jiffyondemand-com` | Jiffy On Demand Home Services Data | search | $0.005 | 20 | Jiffy On Demand service catalogs, home service professionals, ratings and reviews across Canadian and US cities, one row per entity. |
| `kompass-com` | Kompass B2B Companies and Products | companies, products, search | $0.005 | 20 | Kompass B2B company directories, public contacts and products across 70+ country subdomains, one row per entity. |
| `realtor-com-agents` | Realtor.com Real Estate Agents Directory | search | $0.005 | 10 | US real estate agent profiles, brokerages, ratings, specialties and contact details from Realtor.com, one row per entity. |
| `sanctions-screening` | Sanctions Screening - OFAC, EU and Canada | screen, search | $0.010 | 20 | Screen names against the US OFAC, EU and Canadian sanctions lists with fuzzy, alias-aware matching: one verdict row per name, or search the list entries. |
| `taskrabbit-com` | TaskRabbit Taskers and Services Data | search | $0.005 | 20 | TaskRabbit featured Taskers, profiles, service catalogs and company data across US, UK, Canada and European markets, one row per entity. |
| `thomasnet-com` | Thomasnet US Industrial Suppliers | companies, search | $0.005 | 20 | Thomasnet US industrial supplier profiles, headings, catalogs and categories, one row per entity. |
| `trustpilot-com` | Trustpilot Reviews and Company Profiles | companies, reviews, search | $0.005 | 10 | Trustpilot company profiles with TrustScore, rating breakdown and contact details, public reviews with filters, and business search by keyword and country. |
| `xometry-com` | Xometry Manufacturing Capabilities and Materials | capabilities, case-studies, materials | $0.005 | 10 | Xometry manufacturing capabilities, materials, finishes and case studies, one row per entity. |
| `yelp-com` | Yelp Local Businesses and Reviews Data | search | $0.005 | 10 | Yelp local business listings, phones, ratings, addresses, websites and optional reviews across 27 markets, one row per entity. |

## Food delivery and groceries (13)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `deliveroo-com` | Deliveroo Restaurants and Menu Prices | menu, restaurants | $0.005 | 10 | Deliveroo restaurant listings, menu items, prices, delivery times and reviews across 11 markets, one row per entity. |
| `doordash-com` | DoorDash Restaurants Menus and Stores | reviews, search, stores | $0.005 | 20 | DoorDash restaurant listings, store details, menus, reviews and retail products across the US, Canada, Australia and New Zealand, one row per entity. |
| `foodora-com` | Foodora Restaurants Menus and Offers | restaurants, search | $0.005 | 10 | Foodora restaurants, menu prices, reviews and offers across Norway, Sweden, Austria, Hungary and Czechia, one row per entity. |
| `foodpanda-com` | Foodpanda Asia Restaurants and Menus | restaurants, reviews, search | $0.005 | 20 | Foodpanda restaurants, menus, shops and reviews across 10 Asia-Pacific markets including Singapore, Hong Kong, Malaysia and Taiwan, one row per entity. |
| `grab-com` | GrabFood Menus and GrabMart Catalog | mart, restaurants, search | $0.005 | 10 | GrabFood restaurants, menus and GrabMart grocery products across eight Southeast Asian markets, one row per entity. |
| `ifood-com-br` | iFood Brazil Restaurants and Menus | reviews, search, stores | $0.005 | 10 | Public iFood (Brazil) restaurants, grocery stores, menu items and reviews, one row per entity. |
| `instacart-com` | Instacart Grocery Products and Retailers | products, search | $0.005 | 10 | Instacart grocery products, retailers, storefront collections, guest prices and delivery estimates in the US and Canada, one row per entity. |
| `pedidosya-com` | PedidosYa Latin America Restaurants and Menus | restaurants, search | $0.005 | 20 | PedidosYa restaurant listings, ratings, delivery fees, categories and menu prices across 15 Latin American markets, one row per entity. |
| `rappi-com` | Rappi Latin America Restaurants and Stores | search, stores | $0.005 | 20 | Rappi restaurants, menu items, grocery stores, products and brand locations across nine Latin American markets, one row per entity. |
| `retty-me` | Retty Japan Restaurants and Reviews | restaurants, search | $0.005 | 10 | Retty Japanese restaurant search by keyword, prefecture, area or station, and full restaurant details by id with optional reviews, menu items and photos. Independent data API, not affiliated with Retty. |
| `talabat-com` | Talabat Middle East Restaurants and Menus | restaurants, search | $0.005 | 10 | Talabat restaurants, merchant profiles, menu items, promotions and delivery areas across nine Middle East markets, one row per entity. |
| `ubereats-com` | Uber Eats Restaurants Menus and Search | search, stores | $0.005 | 20 | Uber Eats restaurant listings, full menus, item prices, ratings and delivery search results across global markets, one row per entity. |
| `wolt-com` | Wolt Restaurants Stores and Menus | search, venues | $0.005 | 10 | Wolt restaurant and grocery store listings, city categories and public menu items across Wolt markets, one row per entity. |

## Jobs and freelance (7)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `bayt-com` | Bayt Middle East Jobs and Companies | companies, job-details, search | $0.005 | 20 | Bayt.com job listings, full job descriptions, company profiles and regional locations across the Middle East, one row per entity. |
| `freelancer-com` | Freelancer Jobs Profiles and Contests | contests, freelancers, search | $0.005 | 20 | Freelancer.com public projects, budgets, skills, freelancer profiles, contests and services worldwide, one row per entity. |
| `glassdoor-com` | Glassdoor Jobs Reviews and Salaries | employers, search | $0.005 | 10 | Glassdoor job listings, company overviews, employee reviews, salaries, interviews and benefits across US, UK, Germany and India, one row per entity. |
| `indeed-com` | Indeed Global Job Search | browse, search | $0.005 | 10 | Indeed job listings across 60+ country sites by keyword, location, employment filters or Browse Jobs categories, one row per entity. |
| `linkedin-com` | Public Job Listings Data from LinkedIn | details, search | $0.005 | 10 | Public LinkedIn job listings by keyword, location or employer, or by job id: title, company, location, salary, posted date, description and apply link. Not affiliated with or endorsed by LinkedIn. |
| `seek-com` | SEEK Jobs Reviews and Salaries | employers, search | $0.005 | 10 | SEEK, JobsDB and Jobstreet job listings, company profiles, reviews and salaries across Australia, New Zealand, Hong Kong and Singapore, one row per entity. |
| `upwork-com` | Upwork Jobs Freelancers and Services | freelancers, search, services | $0.005 | 20 | Public Upwork job listings, freelancer profiles and Project Catalog services with budgets, skills and rates, one row per entity. |

## Events and tickets (11)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `axs-com` | AXS Live Events Venues and Tickets Data | search | $0.005 | 20 | AXS live events, venues, performers, offers and ticketing status across 9 international markets, one row per entity. |
| `eventbrite-com` | Eventbrite Events Organizers and Tickets Data | search | $0.005 | 10 | Public Eventbrite events, ticket availability, venues, categories and organizer profiles by city or keyword, one row per entity. |
| `eventim-com` | Eventim Europe Events Venues and Tickets Data | search | $0.005 | 20 | Public Eventim European events, tours, artists, venues, categories and ticket prices across regional storefronts, one row per entity. |
| `gametime-co` | Gametime Events and Ticket Listings | events, listings, search | $0.005 | 10 | Gametime events by artist, team, show or venue, and ticket listings with section, row, quantity and all-in prices (US and Canada), one row per event or listing. |
| `seatgeek-com` | SeatGeek Events and Tickets | discover, events, listings | $0.005 | 10 | SeatGeek events, performers, venues and individual ticket listings with prices and seat locations (US and Canada), one row per entity. |
| `stubhub-com` | StubHub Events Performers and Tickets Data | search | $0.005 | 10 | StubHub event schedules, ticket listings, price ranges, venues and performer catalogs, one row per entity. |
| `ticketmaster-com` | Ticketmaster Events Venues and Pricing Data | search | $0.005 | 10 | Ticketmaster concerts, sports and theater events, venues, artist calendars and ticket prices across 23 markets, one row per entity. |
| `ticketnetwork-com` | TicketNetwork Events and Ticket Listings | listings, schedule, search | $0.005 | 10 | TicketNetwork events by team, artist, show, venue or city, performer and venue schedules, and ticket listings with section, row and price, one row per event, listing, performer or venue. |
| `tickpick-com` | TickPick Events and Prices | events, schedule, search | $0.005 | 10 | TickPick events by team, artist, show, venue or city, with all-in no-fee prices, plus performer and venue schedules and event details (US), one row per event or performer. |
| `viagogo-com` | viagogo Events and Ticket Listings | listings, search | $0.005 | 10 | viagogo events by artist, team, venue or location, with dates, venue and address, and ticket listings for each event: section, row, quantity and price. Independent data API, not affiliated with viagogo. |
| `vividseats-com` | Vivid Seats Events and Ticket Listings | events, listings, search | $0.005 | 10 | Vivid Seats events by artist, team, show or venue, event details with price ranges, and ticket listings with section, row, quantity and price (US), one row per event or listing. |

## Social and news (9)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `hackernews-com` | Hacker News Stories Jobs and Comments | feeds, items, search | $0.005 | 20 | Hacker News stories, Ask HN, Show HN, jobs, polls and nested comments by keyword search, live feeds or item IDs, one row per entity. |
| `nytimes-com` | New York Times Articles | articles, listings, search | $0.005 | 20 | New York Times articles by search, link, section or author: headline, summary, byline, section, tags, dates and lead image, with full text on request. |
| `nextdoor-com` | Nextdoor Neighborhoods and Businesses Data | search | $0.005 | 20 | Public Nextdoor local businesses, neighborhood directories, categories, contact details and recommendations across 5 markets, one row per entity. |
| `whatsapp-com` | Public Chat Groups and Channels Data | discover, links, pages | $0.005 | 20 | Public WhatsApp group invites and channels: name, picture, description, followers, link status, group search by keyword, and click-to-chat links on given pages. |
| `reddit-com` | Public Posts and Comments Data from Reddit | search | $0.005 | 10 | Public Reddit posts, subreddit feeds, comment threads and community metadata, one row per entity. Not affiliated with or endorsed by Reddit. |
| `tiktok-com` | Public Video and Creator Metadata from TikTok | hashtags, profiles, search, videos | $0.005 | 10 | Public TikTok video and creator metadata by keyword, hashtag, profile or video link: caption, counts, music, hashtags and public links. No video files. Not affiliated with or endorsed by TikTok. |
| `rednote-com` | RedNote (Xiaohongshu) Notes and Creators | channels, creators, notes | $0.007 | 20 | RedNote (Xiaohongshu) notes by link or channel with text, images, video and counts, and Pugongying creator rankings with followers, prices and engagement. |
| `substack-com` | Substack Posts and Newsletters | posts, publications, search | $0.005 | 20 | Substack newsletter posts by publication or link with optional full text of free posts, comments, and search for posts, notes and publications. |
| `telegram-com` | Telegram Public Channels and Posts Data | search | $0.005 | 20 | Public Telegram channel posts, channel profiles, view counts, reactions, links and search results, one row per entity. |

## Movies and entertainment (3)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `douban-com` | Douban Movies Books and Community Data | search | $0.005 | 20 | Douban movie, TV, book and music records, ratings, cast, reviews, member profiles and group topics, one row per entity. |
| `imdb-com` | IMDb Movies Series and People Data | search | $0.005 | 20 | IMDb movie and TV title details, ratings, vote counts, cast profiles, search results and Top 250 charts, one row per entity. |
| `listennotes-com` | Listen Notes Podcast Charts and Details | best-podcasts, hot, podcasts | $0.005 | 10 | Listen Notes podcast details by link with Listen Score, global rank, publisher, genres and episodes, the best podcasts by genre and country, and the daily hot episode list. Independent data API, not affiliated with Listen Notes. |

## Finance and prediction markets (4)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `bloomberg-com` | Bloomberg News and Market Data | articles, news, quotes | $0.005 | 20 | Bloomberg stories by section, search or link with optional full text, plus quotes, company profiles, financial statements and intraday charts by ticker. |
| `polymarket-com` | Polymarket Odds, Events and Markets | events, odds, search | $0.005 | 10 | Polymarket prediction-market odds and market data by keyword: outcome prices, bid/ask, last trade, 24h volume, liquidity, end date. |
| `sec-edgar` | SEC EDGAR Filings and Financials Data | filings, financials, search | $0.005 | 20 | SEC EDGAR filings, full-text search and XBRL financial facts for US public companies by ticker, CIK or name: one row per filing, document or reported value. |
| `finance-yahoo-com` | Yahoo Finance Quotes and Market Data | quotes, screeners, search | $0.005 | 20 | Yahoo Finance quotes for stocks, ETFs, funds, indices and currencies, with price history, options, financials and news on request, screeners and symbol search. |

## AI, developer and tools (4)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `github-com` | GitHub Repositories Issues and Profiles Data | search | $0.005 | 5 | Public GitHub repositories, issues, pull requests, discussions, code, users and organization catalogs, one row per entity. |
| `huggingface-co` | Hugging Face Models Datasets and Spaces Data | search | $0.005 | 20 | Public Hugging Face models, datasets, Spaces, papers, collections, files and repository metadata, one row per entity. |
| `openrouter-ai` | OpenRouter AI Models Prices and Rankings | models, rankings, search | $0.005 | 20 | OpenRouter AI models with per-token prices, context sizes and provider endpoints with latency and uptime, catalog search and model and app token rankings. Independent data API, not affiliated with OpenRouter. |
| `stealth-web` | Web Page to Markdown API | markdown, scrape | $0.003 | 8 | Turn any public web page into clean Markdown with optional main-content extraction, page title and metadata, plus strong anti-bot fetching; one row per page. |

## Sports data (34)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `4racing-com` | 4Racing South Africa Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: 4Racing (South Africa). Horse racing cards and results. |
| `bc-game-com` | BC.Game Odds and Player Props Data API | odds, props | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: BC.Game. Sportsbook odds and player props, one row per entity. |
| `bet365-com` | bet365 Player Props and Horse Racing Data API | props, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: bet365. Player props and horse racing cards and results. |
| `betano-de` | Betano Germany Sports Odds Data API | catalog, odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Betano Germany fixtures with decimal odds, live scores and leagues. |
| `betfred-com` | Betfred Horse Racing and Lottery Data API | lottery, racing | $0.004 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Betfred. Horse racing cards and results and lottery draw results. |
| `betmgm-com` | BetMGM Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: BetMGM. Sportsbook odds, one row per entity. |
| `betonline-ag` | BetOnline Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: BetOnline. Sportsbook odds, one row per entity. |
| `bovada-lv` | Bovada Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Bovada. Sportsbook odds, one row per entity. |
| `bwin-com` | bwin Odds and Horse Racing Data API | odds, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: bwin. Sportsbook odds and horse racing cards and results. |
| `caesars-com` | Caesars Sportsbook Odds Data API | catalog, odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Caesars Sportsbook odds per US state, events and in-play markets. |
| `draftkings-com` | DraftKings Odds and Player Props Data API | odds, props | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: DraftKings. Sportsbook odds and player props, one row per entity. |
| `emirates-racing-com` | Emirates Racing Authority Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Emirates Racing Authority. Horse racing cards and results. |
| `equibase-com` | Equibase Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Equibase. Horse racing cards and results, one row per entity. |
| `fanduel-com` | FanDuel Odds and Player Props Data API | odds, props | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: FanDuel. Sportsbook odds and player props, one row per entity. |
| `france-galop-com` | France Galop Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: France Galop. Horse racing cards and results, one row per entity. |
| `horse-racing` | Global Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Racecards, runners, odds and results from 10+ countries, one row per entity. |
| `nar-com` | Japan NAR Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Japan NAR (local racing). Horse racing cards and results. |
| `jra-com` | Japan Racing Association Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Japan Racing Association. Horse racing cards and results. |
| `ladbrokes-com` | Ladbrokes Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Ladbrokes. Sportsbook odds, one row per entity. |
| `letrot-com` | LeTrot Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: LeTrot. Horse racing cards and results, one row per entity. |
| `loveracing-nz-com` | LoveRacing NZ Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: LoveRacing.nz. Horse racing cards and results, one row per entity. |
| `nhra-co-za` | NHRA South Africa Horse Racing Data API | racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: NHRA South Africa. Horse racing cards and results. |
| `orbitxch-com` | Orbit Exchange Betting Exchange Prices API | markets, prices | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Orbit Exchange markets, back/lay prices and in-play scores. |
| `paddypower-com` | Paddy Power Odds and Horse Racing Data API | odds, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Paddy Power. Sportsbook odds and horse racing cards and results. |
| `pinnacle-com` | Pinnacle Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Pinnacle. Sportsbook odds, one row per entity. |
| `player-props` | Player Props and DFS Projections API | props | $0.001 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Player prop lines and pick'em projections by league, one row per line. |
| `prizepicks-com` | PrizePicks Player Props Data API | props | $0.001 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: PrizePicks. Player props, one row per entity. |
| `ps3838-com` | PS3838 Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: PS3838. Sportsbook odds, one row per entity. |
| `sports-odds` | Sports Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Pre-match odds and events from 15 sportsbooks in one row shape. |
| `sportsbet-com-au` | Sportsbet Odds and Horse Racing Data API | odds, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Sportsbet. Sportsbook odds and horse racing cards and results. |
| `stake-com` | Stake Odds Data API | odds | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Stake. Sportsbook odds, one row per entity. |
| `underdogfantasy-com` | Underdog Fantasy Player Props Data API | props | $0.001 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: Underdog Fantasy. Player props, one row per entity. |
| `unibet-com-au` | Unibet Australia Odds and Horse Racing Data API | odds, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Source: Unibet Australia. Sportsbook odds and horse racing cards and results. |
| `williamhill-com` | William Hill Odds and Horse Racing Data API | odds, racing | $0.002 | 20 | Public data only; not a gambling operator; no wagering; not betting advice. 21+. Data source: William Hill. Sportsbook odds and horse racing cards and results. |

## Cars and vehicles (17)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `autoscout24-com` | AutoScout24 Car Listings Prices and Dealers | dealers, listings, search | $0.005 | 20 | AutoScout24 car listings across Europe and Switzerland by make, model or link: price, mileage, year, fuel, gearbox and seller, plus dealer profiles. Independent data API, not affiliated with AutoScout24. |
| `autotrader-com` | AutoTrader Car Listings Canada and UK | listings, search | $0.005 | 10 | AutoTrader Canada and UK car listings by make, model or keyword: price, year, mileage, location, dealer, and full Canadian listing details by id with VIN, specs and equipment. Independent data API, not affiliated with AutoTrader. |
| `bringatrailer-com` | Bring a Trailer Auctions and Sold Prices | listings, live, results | $0.005 | 20 | Bring a Trailer live collector-car auctions, completed auction results with sold prices and high bids, and full listing details by link: year, make, model, mileage, location and seller. Independent data API, not affiliated with Bring a Trailer. |
| `carfax-com` | CARFAX Used Car Listings VIN and Dealers | dealers, search, vin | $0.005 | 20 | Used cars for sale on CARFAX by make, model or VIN: price, mileage, history highlights, dealer and location. Listings only, no vehicle history reports. Independent data API, not affiliated with CARFAX. |
| `cargurus-com` | CarGurus Car Listings and Dealer Reviews | dealer-reviews, listings, search | $0.005 | 20 | CarGurus car listings in the US, Canada and UK with price, deal rating, market value, mileage, VIN and dealer, by search or listing id, plus dealer reviews. Independent data API, not affiliated with CarGurus. |
| `carsandbids-com` | Cars & Bids Auctions and Sold Prices | auctions, live, past | $0.005 | 20 | Cars & Bids live enthusiast-car auctions, completed results with sale price or high bid, and full auction details by link: VIN, mileage, specs, highlights, flaws, bids and comments. Independent data API, not affiliated with Cars & Bids. |
| `cars-com` | Cars.com Car Listings Prices and Dealers | dealers, listings, search | $0.005 | 20 | Cars.com new and used cars for sale by make, model or VIN: price, mileage, year, trim, deal rating and dealer, with ZIP radius filters and dealer inventories. Independent data API, not affiliated with Cars.com. |
| `carsales-com-au` | Carsales Australian Car Listings | listings, search | $0.005 | 20 | Carsales Australian new and used car listings by keyword, make or model with state, price, year and odometer filters, and full listing details: specs, features, seller and price notes. Independent data API, not affiliated with carsales. |
| `che168-com` | che168 China Used Car Listings and Dealers | cars, dealers, search | $0.005 | 20 | che168 used cars for sale in China by brand, series, keyword or link: price, mileage, age, gearbox, fuel and city, plus dealer profiles and their stock. Independent data API, not affiliated with che168. |
| `clutch-ca` | Clutch Canada Used Car Listings and Prices | search, vehicles | $0.005 | 10 | Clutch used cars for sale in Canada by keyword or vehicle number: price for your province, mileage, year, trim, features and condition, with make and body filters. Independent data API, not affiliated with Clutch. |
| `coches-net` | Coches.net Spain Car Ads and Prices | ads, search | $0.005 | 20 | coches.net car, van and motorcycle ads in Spain by type or search: price, year, km, fuel, body, province and seller, with full details and price history. Independent data API, not affiliated with coches.net. |
| `copart-com` | Copart Salvage Auto Auction Lots and Sales | lots, sales, search | $0.005 | 10 | Copart salvage and used vehicle lots by keyword or lot number: current bid, damage, title, odometer, yard and sale date, plus the sale calendar for each Copart site. Independent data API, not affiliated with Copart. |
| `iaai-com` | IAA Salvage Vehicle Auctions and Listings | auctions, listings, vehicles | $0.005 | 10 | IAA (Insurance Auto Auctions) salvage vehicles by id or listing: damage, odometer, title, estimated repair cost, branch and sale date, plus the auction calendar. Independent data API, not affiliated with IAA (Insurance Auto Auctions). |
| `kbb-com` | Kelley Blue Book Car Values and Listings | listings, model-years, values | $0.005 | 10 | Kelley Blue Book cars for sale by make and model, private party values by vehicle id or VIN, and model year pricing with Fair Purchase Price and trims. Independent data API, not affiliated with Kelley Blue Book. |
| `mobile-de` | mobile.de Car Listings Prices and Dealers | dealers, listings, search | $0.005 | 20 | mobile.de vehicle listings in Germany by make, model or link: price, first registration, mileage, fuel and seller, plus dealer inventories. Independent data API, not affiliated with mobile.de. |
| `finder-porsche-com` | Porsche Finder New and Pre-Owned Listings | listings, search | $0.005 | 10 | Porsche Finder new, used and Approved Porsches by market or listing: price, model, year, mileage, options, colour and dealer, in 20+ Porsche Finder markets. Independent data API, not affiliated with Porsche. |
| `tesla-com-inventory` | Tesla Inventory New and Used Cars | search, vin | $0.005 | 20 | New and used Teslas for sale in 50+ markets by model or VIN: price, trim, paint, year, odometer and pickup location, as Tesla's inventory pages show them. Independent data API, not affiliated with Tesla. |

## Video and music (6)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `music-apple-com` | Apple Music Catalog Metadata and Charts | charts, lookup, search | $0.005 | 20 | Apple Music catalog metadata: search results, albums, songs, artists and playlists by link, id or ISRC, track lists and credits, and the top charts of any storefront. Independent data API, not affiliated with Apple. |
| `bilibili-com` | Bilibili Videos Rankings and Search | rankings, search, videos | $0.005 | 20 | Bilibili video search, video details with views, likes, coins, favourites and danmaku counts, optional top comments, and the trending and category ranking boards. Independent data API, not affiliated with Bilibili. |
| `spotify-com` | Spotify Tracks, Artists and Podcasts | items, search | $0.005 | 20 | Spotify tracks, albums, artists, playlists, podcasts and episodes by link or search, with play counts, monthly listeners, and ISRC and credits on request. |
| `twitch-tv` | Twitch Channels Streams and Categories | categories, channels, search | $0.005 | 20 | Twitch channels, live streams and categories: search, channel profiles with followers and last broadcast, optional videos, clips and schedule, and live streams per category. Independent data API, not affiliated with Twitch. |
| `youtube-shorts-scraper` | YouTube Shorts Search and Views | search | $0.005 | 20 | YouTube Shorts by search words or from channels: title, channel, view count, thumbnail and link, one row per Short. |
| `youtube-research-scraper` | YouTube Videos, Channels, Comments and Transcripts | channels, search, videos | $0.005 | 20 | Public YouTube data: search results, channel videos, video details with engagement counts, comments and transcripts, one row per video, channel or comment. |

## Other (5)

| Slug | Source | Endpoints | Price/row | Max rows | What you get |
|---|---|---|---|---|---|
| `facebook-com` | Ad Library Ads and Advertisers Data | pages, search | $0.005 | 10 | Public Meta Ad Library ads by keyword or advertiser Page: ad text, creatives, run dates and advertiser details. Not affiliated with or endorsed by Meta. |
| `tiktok-ads-com` | Ad Library and Top Ads Data from TikTok | ad-details, ads, top-ads | $0.005 | 10 | TikTok ad data: EU Ad Library ads by keyword, advertiser or ad id with reach and targeting, plus Top Ads rankings by country over 7 or 30 days. Not affiliated with or endorsed by TikTok. |
| `email-risk-validator` | Email Risk Validator | validate | $0.002 | 20 | Check emails before sending: syntax, domain and MX, provider, disposable, free and role accounts, typos, SPF and DMARC. DNS checks only, no SMTP probing. |
| `google-ads-transparency-vn` | Google Ads Transparency Creatives (237 Regions) | ads | $0.005 | 20 | Ads an advertiser runs on Google, from the public Ads Transparency Center: creative ID, format, first and last shown dates and platforms, in 237 regions. |
| `phone-number-intelligence` | Phone Number Intelligence | validate | $0.002 | 20 | Validate phone numbers for any region: E.164, international and national formats, type, region, carrier and time zones, from offline numbering-plan data. |
