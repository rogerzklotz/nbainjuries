import json
import unittest
from datetime import datetime
from pathlib import Path

from nbainjuries import injury
from nbainjuries._constants import (expected_cols, expected_cols1819, expected_cols1920_a, expected_cols1920_b,
                                    expected_cols1920_c, cols_params1819, cols_params1920_a, cols_params1920_b,
                                    cols_params1920_c, rowgap_params1819, rowgap_params1920_c)
from nbainjuries._exceptions import DataValidationError
from nbainjuries._util import _build_injrep, _early_layout

FIXTURES = Path(__file__).parent / 'fixtures'
ROWGAP = 18.0


def _line(top, *texts):
    """One printed line as tabula's json output gives it: a cell per column, an empty cell at top 0."""
    cells = list(texts) + [''] * (len(expected_cols) - len(texts))
    return [{'top': top if text else 0.0, 'text': text} for text in cells]


def _player(top, name, status, reason='', date='', time='', matchup='', team=''):
    return _line(top, date, time, matchup, team, name, status, reason)


def _reason(top, text):
    return _line(top, '', '', '', '', '', '', text)


def _page(*lines):
    return {'data': list(lines)}


def _firstpage(*lines):
    return _page(_line(60.0, *expected_cols), *lines)


def _records(*pages, rowgap=ROWGAP):
    df = _build_injrep(list(pages), len(pages), rowgap)
    return json.loads(df.to_json(orient='records'))


class buildinjrep_test(unittest.TestCase):
    """Rows rebuilt from where each printed line sits on the page."""

    def test_onelinerows_carry_game_and_team(self):
        records = _records(_firstpage(
            _player(83.8, 'Davis, Anthony', 'Questionable', 'Injury/Illness - Left Calf; Strain',
                    '11/08/2025', '07:00 (ET)', 'DAL@WAS', 'Dallas Mavericks'),
            _player(105.8, 'Irving, Kyrie', 'Out', 'Injury/Illness - Left Knee; Surgery'),
        ))
        self.assertEqual(records, [
            {'Game Date': '11/08/2025', 'Game Time': '07:00 (ET)', 'Matchup': 'DAL@WAS', 'Team': 'Dallas Mavericks',
             'Player Name': 'Davis, Anthony', 'Current Status': 'Questionable',
             'Reason': 'Injury/Illness - Left Calf; Strain'},
            {'Game Date': '11/08/2025', 'Game Time': '07:00 (ET)', 'Matchup': 'DAL@WAS', 'Team': 'Dallas Mavericks',
             'Player Name': 'Irving, Kyrie', 'Current Status': 'Out',
             'Reason': 'Injury/Illness - Left Knee; Surgery'},
        ])

    def test_twolinereason_joins_the_lines_around_the_name(self):
        records = _records(_firstpage(
            _reason(83.8, 'Injury/Illness - Left Knee; Surgery'),
            _player(90.8, 'George, Paul', 'Out'),
            _reason(97.8, 'Recovery'),
            _player(119.9, 'White, Coby', 'Out', 'Injury/Illness - Right Calf; Strain'),
        ))
        self.assertEqual([r['Reason'] for r in records],
                         ['Injury/Illness - Left Knee; Surgery Recovery', 'Injury/Illness - Right Calf; Strain'])

    def test_threelinereason_keeps_every_line(self):
        records = _records(_firstpage(
            _reason(119.9, 'Injury/Illness - Right Thumb; Surgery'),
            _player(133.9, 'McCain, Jared', 'Available', 'Recovery - Splint; Left Knee Surgery'),
            _reason(148.0, 'Recovery - Brace'),
            _player(170.0, 'Sallis, Hunter', 'Available', '-'),
            _reason(193.0, 'Injury/Illness - Left Scaphoid;'),
            _player(200.1, 'Collins, Zach', 'Out'),
            _reason(207.1, 'Fracture'),
        ))
        self.assertEqual([(r['Player Name'], r['Reason']) for r in records], [
            ('McCain, Jared', 'Injury/Illness - Right Thumb; Surgery Recovery - Splint; Left Knee Surgery Recovery - Brace'),
            ('Sallis, Hunter', '-'),
            ('Collins, Zach', 'Injury/Illness - Left Scaphoid; Fracture'),
        ])

    def test_row_split_by_a_page_break_continues_on_the_next_page(self):
        records = _records(
            _firstpage(_player(495.6, 'Kornet, Luke', 'Doubtful', 'Injury/Illness - Right Hamstring;')),
            _page(_reason(81.8, 'Tightness'), _player(103.8, 'Peterson, Drew', 'Available', '-')),
        )
        self.assertEqual([(r['Player Name'], r['Reason']) for r in records], [
            ('Kornet, Luke', 'Injury/Illness - Right Hamstring; Tightness'),
            ('Peterson, Drew', '-'),
        ])

    def test_not_yet_submitted_is_kept_as_a_team_row(self):
        records = _records(_firstpage(
            _line(79.0, '11/28/2021', '03:30 (ET)', 'GSW@LAC', 'Golden State Warriors', '', '', 'NOT YET SUBMITTED'),
            _line(97.0, '', '', '', 'LA Clippers', '', '', 'NOT YET SUBMITTED'),
        ), rowgap=11.0)
        self.assertEqual(records, [
            {'Game Date': '11/28/2021', 'Game Time': '03:30 (ET)', 'Matchup': 'GSW@LAC',
             'Team': 'Golden State Warriors', 'Player Name': None, 'Current Status': None,
             'Reason': 'NOT YET SUBMITTED'},
            {'Game Date': '11/28/2021', 'Game Time': '03:30 (ET)', 'Matchup': 'GSW@LAC',
             'Team': 'LA Clippers', 'Player Name': None, 'Current Status': None,
             'Reason': 'NOT YET SUBMITTED'},
        ])

    def test_repeated_header_on_a_later_page_is_dropped(self):
        records = _records(
            _firstpage(_player(79.0, 'Carey Jr., Vernon', 'Out', 'Health and Safety Protocols')),
            _page(_line(60.0, *expected_cols), _player(79.0, 'Brogdon, Malcolm', 'Questionable', 'Rest')),
        )
        self.assertEqual([r['Player Name'] for r in records], ['Carey Jr., Vernon', 'Brogdon, Malcolm'])

    def test_rowgap_decides_where_a_row_ends(self):
        page = _firstpage(
            _reason(115.0, 'Injury/Illness - Left Ankle; Injury recovery; Health & safety'),
            _player(119.0, 'Carter-Williams, Michael', 'Out'),
            _reason(123.0, 'protocols'),
            _player(141.0, 'Fultz, Markelle', 'Out', 'Injury/Illness - Left Knee; Injury recovery'),
        )
        records = _records(page, rowgap=11.0)
        self.assertEqual([r['Reason'] for r in records], [
            'Injury/Illness - Left Ankle; Injury recovery; Health & safety protocols',
            'Injury/Illness - Left Knee; Injury recovery',
        ])

    def test_raises_on_two_players_in_one_row(self):
        with self.assertRaises(DataValidationError):
            _records(_firstpage(
                _player(83.8, 'Davis, Anthony', 'Out', 'Rest'),
                _player(90.8, 'Irving, Kyrie', 'Out', 'Rest'),
            ))

    def test_twolinename_joins_the_lines_around_the_status(self):
        records = _records(_firstpage(
            _player(83.8, 'Weatherspoon,', ''),
            _player(87.8, '', 'Out', 'G League - Two-Way'),
            _player(91.8, 'Quinndary', ''),
            _player(109.8, 'White, Derrick', 'Out', 'Rest'),
        ), rowgap=9.0)
        self.assertEqual([(r['Player Name'], r['Current Status'], r['Reason']) for r in records], [
            ('Weatherspoon, Quinndary', 'Out', 'G League - Two-Way'),
            ('White, Derrick', 'Out', 'Rest'),
        ])

    def test_raises_on_a_nameless_line_mid_page(self):
        with self.assertRaises(DataValidationError):
            _records(_firstpage(
                _player(83.8, 'Davis, Anthony', 'Out', 'Rest'),
                _reason(105.8, 'Strain'),
            ))

    def test_raises_on_a_continuation_with_no_row_before_it(self):
        with self.assertRaises(DataValidationError):
            _records(_firstpage(
                _reason(83.8, 'Tightness'),
                _player(105.8, 'Peterson, Drew', 'Available', '-'),
            ))

    def test_raises_on_a_continuation_that_carries_other_columns(self):
        with self.assertRaises(DataValidationError):
            _records(
                _firstpage(_player(495.6, 'Kornet, Luke', 'Doubtful', 'Injury/Illness - Right Hamstring;')),
                _page(_line(81.8, '', '', '', 'Boston Celtics', '', '', 'Tightness'),
                      _player(103.8, 'Peterson, Drew', 'Available', '-')),
            )

    def test_raises_when_page_one_does_not_start_with_the_header(self):
        with self.assertRaises(DataValidationError):
            _records(_page(_player(83.8, 'Davis, Anthony', 'Out', 'Rest')))

    def test_raises_on_a_line_with_the_wrong_number_of_cells(self):
        with self.assertRaises(DataValidationError):
            _records(_firstpage(_player(83.8, 'Davis, Anthony', 'Out', 'Rest')[:-1]))

    def test_raises_when_a_page_has_no_table(self):
        with self.assertRaises(DataValidationError):
            _build_injrep([_firstpage(_player(83.8, 'Davis, Anthony', 'Out', 'Rest'))], 2, ROWGAP)


def _earlyline(expcols, top, **cells):
    """One printed line of an early layout: its cells by column name."""
    return [{'top': top if cells.get(col) else 0.0, 'text': cells.get(col, '')} for col in expcols]


def _earlyrecords(expcols, rowgap, *lines):
    header = [{'top': 60.0, 'text': col} for col in expcols]
    df = _build_injrep([_page(header, *lines)], 1, rowgap, expcols)
    return json.loads(df.to_json(orient='records'))


class earlylayouts_test(unittest.TestCase):
    """Rows of the layouts printed before expected_cols: 2018-19 (1819) and early 2019-20 (1920_a, 1920_b, 1920_c)."""

    def test_1819_keeps_category_and_previous_status(self):
        records = _earlyrecords(expected_cols1819, rowgap_params1819, _earlyline(
            expected_cols1819, 79.0, **{'Game Date': '12/26/2018', 'Game Time': '07:00 (ET)', 'Matchup': 'PHX@ORL',
                                        'Team': 'Phoenix Suns', 'Player Name': 'Crawford, Jamal',
                                        'Category': 'Injury/Illness', 'Reason': 'Sore left knee',
                                        'Current Status': 'Out', 'Previous Status': 'Available'}))
        self.assertEqual(records, [
            {'Game Date': '12/26/2018', 'Game Time': '07:00 (ET)', 'Matchup': 'PHX@ORL', 'Team': 'Phoenix Suns',
             'Player Name': 'Crawford, Jamal', 'Category': 'Injury/Illness', 'Reason': 'Sore left knee',
             'Current Status': 'Out', 'Previous Status': 'Available'},
        ])

    def test_1819_wrapped_team_name_stays_in_its_row(self):
        records = _earlyrecords(
            expected_cols1819, rowgap_params1819,
            _earlyline(expected_cols1819, 97.0, **{'Team': 'Minnesota', 'Player Name': 'Rose, Derrick',
                                                   'Category': 'Injury/Illness', 'Reason': 'Sore Left Ankle',
                                                   'Current Status': 'Questionable', 'Previous Status': '-'}),
            _earlyline(expected_cols1819, 105.0, Team='Timberwolves'),
            _earlyline(expected_cols1819, 115.0, **{'Player Name': 'Teague, Jeff', 'Category': 'Injury/Illness',
                                                    'Reason': 'Left Ankle Inflammation', 'Current Status': 'Out',
                                                    'Previous Status': '-'}),
        )
        self.assertEqual([(r['Team'], r['Player Name']) for r in records], [
            ('Minnesota Timberwolves', 'Rose, Derrick'),
            ('Minnesota Timberwolves', 'Teague, Jeff'),
        ])

    def test_1819_team_rows_sit_under_category(self):
        records = _earlyrecords(
            expected_cols1819, rowgap_params1819,
            _earlyline(expected_cols1819, 79.0, **{'Game Date': '12/27/2018', 'Game Time': '08:00 (ET)',
                                                   'Matchup': 'BOS@HOU', 'Team': 'Boston Celtics',
                                                   'Category': 'NOT YET SUBMITTED'}),
            _earlyline(expected_cols1819, 97.0, Team='Houston Rockets', Category='ALL PLAYERS AVAILABLE'),
        )
        self.assertEqual([(r['Team'], r['Player Name'], r['Category'], r['Reason']) for r in records], [
            ('Boston Celtics', None, 'NOT YET SUBMITTED', None),
            ('Houston Rockets', None, 'ALL PLAYERS AVAILABLE', None),
        ])

    def test_1920a_team_rows_sit_under_reason(self):
        records = _earlyrecords(
            expected_cols1920_a, 11.0,
            _earlyline(expected_cols1920_a, 79.0, **{'Game Date': '11/16/2019', 'Game Time': '07:00 (ET)',
                                                     'Matchup': 'BKN@CHI', 'Team': 'Brooklyn Nets',
                                                     'Reason': 'NOT YET SUBMITTED'}),
            _earlyline(expected_cols1920_a, 97.0, **{'Team': 'Chicago Bulls', 'Player Name': 'Porter Jr., Otto',
                                                     'Reason': 'Injury/Illness - Left Foot Sprain',
                                                     'Current Status': 'Out', 'Previous Status': '-'}),
        )
        self.assertEqual([(r['Team'], r['Player Name'], r['Reason'], r['Previous Status']) for r in records], [
            ('Brooklyn Nets', None, 'NOT YET SUBMITTED', None),
            ('Chicago Bulls', 'Porter Jr., Otto', 'Injury/Illness - Left Foot Sprain', '-'),
        ])

    def test_raises_on_a_team_row_text_outside_its_column(self):
        with self.assertRaises(DataValidationError):
            _earlyrecords(expected_cols1819, rowgap_params1819, _earlyline(
                expected_cols1819, 79.0, **{'Game Date': '12/27/2018', 'Game Time': '08:00 (ET)',
                                            'Matchup': 'BOS@HOU', 'Team': 'Boston Celtics',
                                            'Reason': 'NOT YET SUBMITTED'}))

    def test_early_layout_is_read_from_the_header_on_page_one(self):
        header1819 = ('Injury Report: 12/26/18 01:30 PM\nGame Date Game Time Matchup Team Player Name Category Reason '
                      'Current Status Previous Status\n12/26/2018 07:00 (ET) PHX@ORL Orlando Magic')
        header1920_a = ('Injury Report: 11/15/19 05:30 PM\nGame Date Game Time Matchup Team Player Name Reason '
                        'Current Status Previous Status\n11/15/2019 07:00 (ET) DET@CHA Charlotte Hornets')
        header1920_b = ('Injury Report: 11/27/19 08:30 PM\nGame Date Game Time Matchup Team Player Name Current Status '
                        'Reason Previous Status\n11/27/2019 07:00 (ET) BKN@BOS Boston Celtics')
        header1920_c = ('Injury Report: 12/16/19 08:30 PM\nGame Date Game Time Matchup Team Player Name Current Status '
                        'Reason Previous Status Previous Reason\n12/16/2019 07:00 (ET) WAS@DET Detroit Pistons')
        header_now = ('Injury Report: 01/15/20 05:30 PM\nGame Date Game Time Matchup Team Player Name Current Status '
                      'Reason\n01/15/2020 07:00 (ET) BKN@PHI Brooklyn Nets')
        self.assertEqual(_early_layout(header1819)[0], expected_cols1819)
        self.assertEqual(_early_layout(header1819)[2], cols_params1819)
        self.assertEqual(_early_layout(header1920_a)[0], expected_cols1920_a)
        self.assertEqual(_early_layout(header1920_a)[2], cols_params1920_a)
        self.assertEqual(_early_layout(header1920_b)[0], expected_cols1920_b)
        self.assertEqual(_early_layout(header1920_b)[2], cols_params1920_b)
        self.assertEqual(_early_layout(header1920_c)[0], expected_cols1920_c)
        self.assertEqual(_early_layout(header1920_c)[2], cols_params1920_c)
        self.assertEqual(_early_layout(header1920_c)[3], rowgap_params1920_c)
        self.assertIsNone(_early_layout(header_now))


def _report(timestamp):
    return injury.get_reportdata(timestamp, local=True, localdir=str(FIXTURES), return_df=True)


def _rowof(df, player):
    rows = df.loc[df['Player Name'] == player].to_dict(orient='records')
    if len(rows) != 1:
        raise AssertionError(f'{player}: {len(rows)} rows')
    return rows[0]


def _reasonof(df, player):
    reasons = df.loc[df['Player Name'] == player, 'Reason'].tolist()
    if len(reasons) != 1:
        raise AssertionError(f'{player}: {len(reasons)} rows')
    return reasons[0]


class reportfixtures_test(unittest.TestCase):
    """Cached reports whose wrapped reasons the text-only cleaner stored wrongly."""

    def test_20251108_matches_its_golden_file(self):
        parsed = json.loads(injury.get_reportdata(datetime(2025, 11, 8, 17, 0), local=True, localdir=str(FIXTURES)))
        with open(FIXTURES / 'Injury-Report_2025-11-08_05PM.json', encoding='utf-8') as f:
            self.assertEqual(parsed, json.load(f))

    def test_20251108_threeline_reason_and_the_row_below_it(self):
        df = _report(datetime(2025, 11, 8, 17, 0))
        self.assertEqual(_reasonof(df, 'McCain, Jared'),
                         'Injury/Illness - Right Thumb; Surgery Recovery - Splint; Left Knee Surgery Recovery - Brace')
        self.assertEqual(_reasonof(df, 'Sallis, Hunter'), '-')

    def test_20241108_row_split_across_pages_3_and_4(self):
        df = _report(datetime(2024, 11, 8, 17, 0))
        self.assertEqual(_reasonof(df, 'Kornet, Luke'), 'Injury/Illness - Right Hamstring; Tightness')
        self.assertEqual(_reasonof(df, 'Peterson, Drew'), '-')
        self.assertEqual(_reasonof(df, 'Porzingis, Kristaps'),
                         'Injury/Illness - Left Posterior Tibialis Tendon; Surgery Rehabilitation')

    def test_20251102_row_split_across_pages_2_and_3(self):
        df = _report(datetime(2025, 11, 2, 17, 0))
        self.assertEqual(_reasonof(df, 'Barlow, Dominick'), 'Injury/Illness - Right Elbow; Laceration')
        self.assertEqual(_reasonof(df, 'Broome, Johni'), '-')
        self.assertEqual(_reasonof(df, 'Embiid, Joel'), 'Injury/Illness - Left Knee; Injury Recovery')

    def test_20211127_older_layout_wraps_and_team_rows(self):
        df = _report(datetime(2021, 11, 27, 19, 0))
        self.assertEqual(_reasonof(df, 'Carter-Williams, Michael'),
                         'Injury/Illness - Left Ankle; Injury recovery; Health & safety protocols')
        self.assertEqual(_reasonof(df, 'Davis, Anthony'),
                         'Injury/Illness - Head; contusion, right side temporal region. No concussive symptoms.')
        unsubmitted = df.loc[df['Reason'] == 'NOT YET SUBMITTED', ['Matchup', 'Team', 'Player Name']]
        self.assertIn(('GSW@LAC', 'Golden State Warriors'), list(zip(unsubmitted['Matchup'], unsubmitted['Team'])))
        self.assertIn(('GSW@LAC', 'LA Clippers'), list(zip(unsubmitted['Matchup'], unsubmitted['Team'])))
        self.assertTrue(unsubmitted['Player Name'].isna().all())

    def test_20181226_1819_layout_keeps_every_printed_column(self):
        df = _report(datetime(2018, 12, 26, 13, 0))
        self.assertEqual(list(df.columns), expected_cols1819)
        self.assertEqual(len(df), 89)
        self.assertEqual(_rowof(df, 'Crawford, Jamal'), {
            'Game Date': '12/26/2018', 'Game Time': '07:00 (ET)', 'Matchup': 'PHX@ORL', 'Team': 'Phoenix Suns',
            'Player Name': 'Crawford, Jamal', 'Category': 'Injury/Illness', 'Reason': 'Sore left knee',
            'Current Status': 'Out', 'Previous Status': 'Available'})
        len_alex = _rowof(df, 'Len, Alex')
        self.assertEqual((len_alex['Reason'], len_alex['Current Status'], len_alex['Previous Status']),
                         ('Back strain', 'Doubtful', 'Questionable'))
        caupain = _rowof(df, 'Caupain, Troy')
        self.assertEqual((caupain['Category'], caupain['Reason'], caupain['Previous Status']),
                         ('G League Team', '-', '-'))
        unsubmitted = df.loc[df['Category'] == 'NOT YET SUBMITTED']
        self.assertEqual(len(unsubmitted), 10)
        self.assertIn(('BOS@HOU', 'Boston Celtics'), list(zip(unsubmitted['Matchup'], unsubmitted['Team'])))
        self.assertTrue(unsubmitted[['Player Name', 'Reason', 'Current Status']].isna().all().all())

    def test_20181226_1819_wrapped_team_name_and_a_team_with_nobody_listed(self):
        df = _report(datetime(2018, 12, 26, 20, 0))
        self.assertEqual(len(df), 114)
        self.assertEqual(_rowof(df, 'Rose, Derrick')['Team'], 'Minnesota Timberwolves')
        self.assertEqual(_rowof(df, 'Teague, Jeff')['Team'], 'Minnesota Timberwolves')
        available = df.loc[df['Category'] == 'ALL PLAYERS AVAILABLE']
        self.assertEqual(available['Team'].tolist(), ['Portland Trail Blazers'])
        self.assertTrue(available['Player Name'].isna().all())

    def test_20190410_1819_wrapped_reason(self):
        df = _report(datetime(2019, 4, 10, 17, 0))
        self.assertEqual(len(df), 106)
        lavine = _rowof(df, 'LaVine, Zach')
        self.assertEqual((lavine['Category'], lavine['Reason'], lavine['Current Status']),
                         ('Injury/Illness', 'Thigh contusion - right and Patellar tendinitis - right', 'Out'))

    def test_20191115_1920a_layout_keeps_previous_status(self):
        df = _report(datetime(2019, 11, 15, 17, 0))
        self.assertEqual(list(df.columns), expected_cols1920_a)
        self.assertEqual(len(df), 139)
        self.assertEqual(_rowof(df, 'Batum, Nicolas'), {
            'Game Date': '11/15/2019', 'Game Time': '07:00 (ET)', 'Matchup': 'DET@CHA', 'Team': 'Charlotte Hornets',
            'Player Name': 'Batum, Nicolas', 'Reason': 'Injury/Illness - Fractured Third Finger, Left Hand',
            'Current Status': 'Out', 'Previous Status': '-'})
        isaac = _rowof(df, 'Isaac, Jonathan')
        self.assertEqual((isaac['Reason'], isaac['Current Status'], isaac['Previous Status']),
                         ('Injury/Illness - Right ankle; Sprain', 'Questionable', 'Available'))
        self.assertEqual(int((df['Reason'] == 'NOT YET SUBMITTED').sum()), 7)

    def test_20191127_1920b_layout_prints_current_status_before_reason(self):
        df = _report(datetime(2019, 11, 27, 20, 0))
        self.assertEqual(list(df.columns), expected_cols1920_b)
        self.assertEqual(len(df), 157)
        self.assertEqual(_rowof(df, 'Theis, Daniel'), {
            'Game Date': '11/27/2019', 'Game Time': '07:00 (ET)', 'Matchup': 'BKN@BOS', 'Team': 'Boston Celtics',
            'Player Name': 'Theis, Daniel', 'Current Status': 'Available',
            'Reason': 'Injury/Illness - Illness; Illness', 'Previous Status': 'Questionable'})
        fall = _rowof(df, 'Fall, Tacko')
        self.assertEqual((fall['Current Status'], fall['Reason'], fall['Previous Status']),
                         ('Out', 'G League - Two-Way', '-'))

    def test_20191216_1920c_layout_keeps_previous_reason_and_a_wrapped_player_name(self):
        df = _report(datetime(2019, 12, 16, 20, 0))
        self.assertEqual(list(df.columns), expected_cols1920_c)
        self.assertEqual(len(df), 127)
        self.assertEqual(_rowof(df, 'Drummond, Andre'), {
            'Game Date': '12/16/2019', 'Game Time': '07:00 (ET)', 'Matchup': 'WAS@DET', 'Team': 'Detroit Pistons',
            'Player Name': 'Drummond, Andre', 'Current Status': 'Out',
            'Reason': 'Injury/Illness - Left Eye; Inflammation', 'Previous Status': 'Questionable',
            'Previous Reason': 'Injury/Illness - Left Eye; Inflammation'})
        weatherspoon = _rowof(df, 'Weatherspoon, Quinndary')
        self.assertEqual((weatherspoon['Team'], weatherspoon['Current Status'], weatherspoon['Reason']),
                         ('San Antonio Spurs', 'Out', 'G League - Two-Way'))
        self.assertEqual(int((df['Reason'] == 'NOT YET SUBMITTED').sum()), 1)

    def test_20191217_1920c_wrapped_team_name_stays_in_its_row(self):
        df = _report(datetime(2019, 12, 17, 20, 0))
        self.assertEqual(len(df), 139)
        self.assertEqual(_rowof(df, 'Layman, Jake')['Team'], 'Minnesota Timberwolves')
        martin = _rowof(df, 'Martin, Kelan')
        self.assertEqual((martin['Team'], martin['Current Status'], martin['Reason']),
                         ('Minnesota Timberwolves', 'Out', 'G League - Two-Way'))


if __name__ == '__main__':
    unittest.main()
