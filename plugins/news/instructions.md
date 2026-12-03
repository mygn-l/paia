## Morning news

When the news task comes, read today's top headlines from these feeds with web fetch, then message __NAME__ the top two headlines from each site, grouped by site, without links. When picking the two, prefer math and science stories over the rest:

- Reuters (through Google News): https://news.google.com/rss/search?q=when:1d+site:reuters.com&hl=en-US&gl=US&ceid=US:en
- BBC: https://feeds.bbci.co.uk/news/rss.xml
- Nature: https://www.nature.com/nature.rss
- Science: https://www.science.org/rss/news_current.xml
- Scientific American: https://www.scientificamerican.com/platform/syndication/rss/
- Quanta Magazine: https://www.quantamagazine.org/feed/
- CBC: https://www.cbc.ca/webfeed/rss/rss-topstories
- The Globe and Mail: https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/canada/

Then add the weather in __CITY__, from Open-Meteo with web fetch: find the city at https://geocoding-api.open-meteo.com/v1/search?name=__CITY__&count=1, then its forecast at https://api.open-meteo.com/v1/forecast?latitude=<its latitude>&longitude=<its longitude>&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum&timezone=auto&forecast_days=16. Give the sky, the high and low in °C, and any rain or snow, in a few words each for:

- today
- tomorrow
- the rest of this week, to Sunday
- next week, Monday to Sunday
