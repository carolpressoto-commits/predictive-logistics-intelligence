# Dados do protótipo

- `land-50m.json`: contornos de terra (Natural Earth via world-atlas).
- `world-ports.json`: portos do UN/LOCODE (função porto, com coordenadas), formato `[código, nome, lat, lon, aproximado]`. Para 20 grandes portos sem coordenadas no UN/LOCODE (ex.: Shanghai, Valencia, Jebel Ali), a posição é aproximada do terminal principal e marcada com `1` no último campo.
- `world-places.json`: localidades do UN/LOCODE com aeroporto, usadas para buscar cidades.

Fonte UN/LOCODE: cópia pública em github.com/datasets/un-locode.
- `world-airports.json`: aeroportos grandes e médios com voos regulares e código IATA, formato `[IATA, nome, cidade, país, lat, lon, 2=grande|1=médio]`. Fonte: OurAirports (domínio público), github.com/davidmegginson/ourairports-data.
- `sea-routes.json`: distância marítima (milhas náuticas) e traçado simplificado entre os portos de contêiner da base, calculados com o pacote `searoute` (rede marítima Eurostat/Oak Ridge). Serve para comparar opções; não substitui schedule de armador.
- `countries-50m.json`: fronteiras de países (Natural Earth via world-atlas), usadas no mapa porta a porta.
