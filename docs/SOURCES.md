# Sources

The ids match the `[tags]` in `ml/generate_dataset.py`. Values we chose ourselves are marked **ASSUMPTION** in the code.

| Id | What we took from it | Reference |
|---|---|---|
| L91 | Net drag coefficient vs solidity, Cd = 0.04 + (−0.04 + 0.33Sn + 6.54Sn² − 4.88Sn³); flow behind one net panel r = 1 − 0.46·Cd | Løland, G. (1991). *Current forces on and flow through fish farms.* PhD thesis, Norwegian Institute of Technology (NTH), Trondheim. |
| N20 | Clean fish-net solidity Sn = 0.22 | Niño et al. (2020). *Water* 12(8), 2238. https://doi.org/10.3390/w12082238 |
| G15 | Fouling can be modelled as an increase in net solidity | [Gansel et al. (2015). Drag of clean and fouled net panels. *PLoS ONE*](https://consensus.app/papers/details/w:997b215f-626c-44e9-9470-ef262db49519/) |
| L25 | Heavily fouled nets reach Sn ≈ 0.73–0.79; Cd levels off at ≈ 1.45–1.57 | [Liu et al. (2025). Critical role of solidity ratio in biofouling assessment. *Computation*](https://consensus.app/papers/details/w:928086af-ae46-4f5f-b42b-98c849c956ab/) |
| B18 | Fouled nets: >10× drag, up to 21 % flow reduction behind one panel (sanity check) | [Bi et al. (2018). Drag on and flow through hydroid-fouled nets. *Ocean Engineering*](https://consensus.app/papers/details/w:a2b48bd5-16b2-4165-a9c0-f28e65df48be/) |
| CO20 | Fouling cuts the water available to a farm by 27–36 % (sanity check) | [Cornejo et al. (2020). Hydrodynamic effect of biofouling in fish cage netting. *Aquaculture*](https://consensus.app/papers/details/w:48e4e47a-6422-4707-8ff2-9ef68ed90eb0/) |
| M17 | **Calibration target:** sea bass cages in Greece, current 0–0.28 m/s, density 10–15 kg/m³, 18–26 °C, in-cage O₂ 10–50 % below outside, hypoxia 40–70 % sat; O₂ lowest at feeding | [Makridis et al. (2017). Oxygen fluctuations in seabass cages. *Aquaculture Research*](https://consensus.app/papers/details/w:5fbf4768-0737-4649-aa9c-065e85e7ee94/) |
| W25a | 6 mg/L design threshold; max density 25 kg/m³; O₂ deficit grows with cage size and low current | [Wen et al. (2025). DO distribution in three ocean-based fish cages. *Aquaculture*](https://consensus.app/papers/details/w:55b7aaac-be9f-4e02-ab95-4c61b4262772/) |
| W25b | O₂ drop ∝ stocking density and ∝ 1/current; strong currents tire fish | [Wen et al. (2025). Currents, stocking density and DO in gravity cages. *J. Offshore Mech. Arct. Eng.*](https://consensus.app/papers/details/w:cb9310e0-a5c4-4c19-a063-27490fb2b2ab/) |
| C99 | Sea bass standard metabolic rate 36 / 65 / 89 / 91 mg O₂/kg/h at 10 / 15 / 20 / 25 °C | [Claireaux & Lagardère (1999). *Journal of Sea Research*](https://consensus.app/papers/details/w:e1f1e332-a8d6-4d43-8338-fa7ca9119b0b/) |
| JP09 | +47 % O₂ uptake after a meal; 50 % sat hypoxia cuts max metabolism and swimming | [Jourdan-Pineau et al. (2009). *Physiol. Biochem. Zool.*](https://consensus.app/papers/details/w:d96c8f96-d2bb-46f1-b7f0-228601b555ed/) |
| N25 | Sea bass hypoxia tolerance (Scrit) for Atlantic vs Mediterranean populations at 18 / 24 °C | [Nati et al. (2025). *Frontiers in Fish Science*](https://consensus.app/papers/details/w:1e3d1398-54ab-4d3a-b985-c8ec84e69c7a/) |
| SZ22 | Sea bass shows thermal stress at 28 °C, critical near 33 °C | [Stavrakidis-Zachou et al. (2022). *PLoS ONE*](https://consensus.app/papers/details/w:be310e4d-ac95-48cd-b1a9-981d24c05d05/) |
| GG92 | O₂ solubility in seawater from temperature and salinity | Garcia & Gordon (1992). *Limnology and Oceanography* 37(6), 1307–1312. |
| J25 | Cape Ghir / Agadir coast: salinity 35.8–36.5, upwelling water 16 °C, pH 7.85–7.95, low O₂ | [Jamal et al. (2025). Seasonal upwelling and ocean acidification along the NW African coast. *Front. Mar. Sci.*](https://www.frontiersin.org/articles/10.3389/fmars.2025.1579941/full) |
| SST | Agadir monthly sea temperature, 10-year mean / min / max (14.5–24.2 °C) | [seatemperature.info, Agadir](https://seatemperature.info/agadir-water-temperature.html) |

## Calibration against field data

Mean oxygen drop inside the cage compared with outside, over 400 simulated episodes:

| Current (m/s) | 0-0.05 | 0.05-0.1 | 0.1-0.2 | 0.2-0.3 | >0.3 |
|---|---|---|---|---|---|
| Mean drop | 33 % | 21 % | 12 % | 7 % | 3 % |

Makridis et al. (2017) measured drops of 10-50 % at 0-0.28 m/s in real sea bass cages. We tuned one constant, `EXCHANGE_EFFICIENCY = 0.20`, to land in that range. This is a calibration, not an independent validation.

## Limits

- The data are simulated. Nothing here was measured in a cage at Agadir.
- Loland's formula comes from clean nets. We cap the drag using Liu 2025, so heavy fouling is approximate.
- The cage is one well-mixed volume. Real cages have oxygen gradients.
- The alarm thresholds (20 % and 45 % flow loss, 0.5 m/s, 14-26 C) are our choices and need checking with farmers.
