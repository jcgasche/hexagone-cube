# OpenStreetMap data of the five station areas

OpenStreetMap data © OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright), downloaded 2026-12-07 with Overpass; query in this file.

| File | Area (south, west, north, east) |
|---|---|
| nordest.json | 48.868, 2.338, 48.900, 2.378 |
| lyon.json | 48.834, 2.362, 48.853, 2.390 |
| montparnasse.json | 48.830, 2.305, 48.848, 2.330 |
| stlazare.json | 48.869, 2.315, 48.884, 2.335 |
| chatelet.json | 48.854, 2.338, 48.867, 2.356 |

Query (BBOX replaced by the area above):

```
[out:json][timeout:180];(way["railway"](BBOX);way["building"="train_station"](BBOX);way["public_transport"~"station|platform"](BBOX);relation["public_transport"="station"](BBOX);node["railway"~"subway_entrance|train_station_entrance|station|stop"](BBOX);way["building"]["name"](BBOX);way["indoor"](BBOX);way["highway"="footway"]["level"](BBOX);way["highway"~"steps|elevator"](BBOX);node["highway"="elevator"](BBOX););out geom tags;
```
