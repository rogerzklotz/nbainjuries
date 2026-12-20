from datetime import datetime

# Default headers
requestheaders = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                                'Chrome/144.0.7559.132 Safari/537.36'}
urlstem_injreppdf = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_*.pdf'

expected_cols = ['Game Date', 'Game Time', 'Matchup', 'Team', 'Player Name', 'Current Status', 'Reason']
# columns of the layouts printed before expected_cols: 18-19 season, then the start of 19-20 in two orders, then
# with Previous Reason
expected_cols1819 = ['Game Date', 'Game Time', 'Matchup', 'Team', 'Player Name', 'Category', 'Reason', 'Current Status',
                     'Previous Status']
expected_cols1920_a = ['Game Date', 'Game Time', 'Matchup', 'Team', 'Player Name', 'Reason', 'Current Status',
                       'Previous Status']
expected_cols1920_b = ['Game Date', 'Game Time', 'Matchup', 'Team', 'Player Name', 'Current Status', 'Reason',
                       'Previous Status']
expected_cols1920_c = ['Game Date', 'Game Time', 'Matchup', 'Team', 'Player Name', 'Current Status', 'Reason',
                       'Previous Status', 'Previous Reason']

# tabula dimensions for area and columns
# area params [top (y1), left(x1), bottom (y1+height), right (x1+width)]
# column params [x2_a (first col, second x coordinate), x1_b, x2_b, x1_c, ...]

area_params2223_a = [34.99559288024902, -0.9998814239502193, 566.508092880249, 843.1051185760498]
cols_params2223_a = [83.5684935760498, 157.24349357604981, 230.9184935760498, 360.3759935760498, 483.5184935760498,
                     590.8734935760498]
# 18-19 and the start of 19-20 - the page of 2223_a with other columns, each boundary 6 left of where its column's
# text starts
area_params1819 = area_params2223_a
cols_params1819 = [66.6, 119.3, 171.9, 262.1, 374.9, 487.7, 600.4, 713.2]
area_params1920_a = area_params2223_a
cols_params1920_a = [75.1, 136.2, 197.3, 302.1, 433.1, 564.1, 695.0]
# 1920_a with Current Status and Reason swapped, each column where 1920_a's sits
area_params1920_b = area_params1920_a
cols_params1920_b = cols_params1920_a
area_params1920_c = area_params2223_a
cols_params1920_c = [66.6, 119.3, 171.9, 262.1, 352.3, 427.5, 589.2, 664.4]
# after Injury-Report_2023-05-02_05PM, for remainder of 22-23
area_params2223_b = [73.14440731048583, 1.7891566230775788, 530.9547264480591, 841.6342937995912]
cols_params2223_b = [113.34753324050922, 190.17547185440083, 259.6363478614809, 415.39710011978167, 576.4200399543764,
                     658.5101661445619]
area_params2324 = [76.30171985626221, 18.31240634193411, 534.1120389938354, 820.2697929691313]
cols_params2324 = [108.82203265418997, 183.545096237564, 255.11084727516163, 371.93141146888723, 543.4787264560698,
                   655.0371030735015]
area_params2425 = [76.30171985626221, 18.312425612640556, 534.1120389938354, 827.6368748466493]
cols_params2425 = cols_params2324
area_params2526 = area_params2425
cols_params2526 = cols_params2425

# row gap params - the largest gap between the tops of consecutive printed lines of one row
# A row's wrapped Reason lines sit around its Player Name line, closer together than the gap between rows
# Measured over 305 reports: 2223_a lines of a row 4 apart, rows 18-19 apart; later layouts 7 or 14 apart, rows 22-23
# Measured over 5 reports: 1920_a as 2223_a; 1819 also wraps a long Team name, its second line 8 below the row's
# first and 10 above the next row's
# Measured over its 4 reports: 1920_c wraps a long Team name as 1819 does
rowgap_params1819 = 9.0
rowgap_params1920_a = 11.0
rowgap_params1920_b = rowgap_params1920_a
rowgap_params1920_c = 9.0
rowgap_params2223_a = 11.0
rowgap_params2223_b = 18.0
rowgap_params2324 = 18.0
rowgap_params2425 = rowgap_params2324
rowgap_params2526 = rowgap_params2425

dictkeydts = {'2122': {'regseastart': datetime(2021, 10, 18, 0, 30),
  'regseaend': datetime(2022, 4, 10, 23, 30),
  'ploffstart': datetime(2022, 4, 15, 0, 30),
  'ploffend': datetime(2022, 6, 16, 23, 30),
  'plinstart': datetime(2022, 4, 11, 0, 30),
  'plinend': datetime(2022, 4, 15, 23, 30),
  'asbstart': datetime(2022, 2, 18, 0, 30),
  'asbend': datetime(2022, 2, 22, 23, 30)},
 '2223': {'regseastart': datetime(2022, 10, 17, 0, 30),
  'regseaend': datetime(2023, 4, 9, 23, 30),
  'ploffstart': datetime(2023, 4, 14, 0, 30),
  'ploffend': datetime(2023, 6, 12, 23, 30),
  'plinstart': datetime(2023, 4, 10, 0, 30),
  'plinend': datetime(2023, 4, 14, 23, 30),
  'asbstart': datetime(2023, 2, 17, 0, 30),
  'asbend': datetime(2023, 2, 21, 23, 30)},
 '2324': {'regseastart': datetime(2023, 10, 24, 17, 30),
  'regseaend': datetime(2024, 4, 14, 23, 30),
  'ploffstart': datetime(2024, 4, 19, 0, 30),
  'ploffend': datetime(2024, 6, 17, 23, 30),
  'plinstart': datetime(2024, 4, 15, 0, 30),
  'plinend': datetime(2024, 4, 19, 23, 30),
  'asbstart': datetime(2024, 2, 16, 0, 30),
  'asbend': datetime(2024, 2, 20, 23, 30)},
 '2425': {'regseastart': datetime(2024, 10, 21, 0, 30),
  'regseaend': datetime(2025, 4, 13, 23, 30),
  'ploffstart': datetime(2025, 4, 18, 0, 30),
  'ploffend': datetime(2025, 6, 22, 23, 30),
  'plinstart': datetime(2025, 4, 14, 0, 30),
  'plinend': datetime(2025, 4, 18, 23, 30),
  'asbstart': datetime(2025, 2, 14, 0, 30),
  'asbend': datetime(2025, 2, 18, 23, 30)},
  '2526': {'regseastart': datetime(2025, 10, 20, 0, 30),
  'regseaend': datetime(2026, 4, 12, 23, 30),
  'ploffstart': datetime(2026, 4, 17, 0, 30),
  'ploffend': datetime(1, 1, 1, 0, 0),
  'plinstart': datetime(2026, 4, 13, 0, 30),
  'plinend': datetime(2026, 4, 17, 23, 30),
  'asbstart': datetime(2026, 2, 13, 0, 30),
  'asbend': datetime(2026, 2, 17, 23, 30)}
}
