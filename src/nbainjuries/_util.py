from os import path, PathLike
from datetime import datetime
import re
import pandas as pd
import PyPDF2
from . import _constants
from ._exceptions import DataValidationError


# URL format boundary due to policy change in reporting: hourly reports before it, quarter-hourly from it
_DT_NEWFMT15M = datetime(2025, 12, 22, 9, 0)  # new inclusive
_STRF_LEGACY = '%I%p'
_STRF_NEW = '%I_%M%p'


def _gen_url(timestamp: datetime) -> str:
    URLstem_date = timestamp.date().strftime('%Y-%m-%d')
    if timestamp < _DT_NEWFMT15M:
        URLstem_time = (timestamp.replace(minute=0)).time().strftime(_STRF_LEGACY)
    else:
        URLstem_time = timestamp.time().strftime(_STRF_NEW)
    return _constants.urlstem_injreppdf.replace('*', URLstem_date + '_' + URLstem_time)


def _gen_filepath(timestamp: datetime, directorypath: str | PathLike) -> str:
    URLstem_date = timestamp.date().strftime('%Y-%m-%d')
    if timestamp < _DT_NEWFMT15M:
        URLstem_time = (timestamp.replace(minute=0)).time().strftime(_STRF_LEGACY)
    else:
        URLstem_time = timestamp.time().strftime(_STRF_NEW)
    filename = 'Injury-Report_' + URLstem_date + '_' + URLstem_time + '.pdf'
    injrep_dlpath = path.join(directorypath, filename)
    return injrep_dlpath


def _pagect_localpdf(filepath: str | PathLike):
    with open(filepath, mode='rb') as injrepfile:
        pdf_reader = PyPDF2.PdfReader(injrepfile)
        pdf_numpgs = len(pdf_reader.pages)
        return pdf_numpgs


def _headtext_localpdf(filepath: str | PathLike) -> str:
    with open(filepath, mode='rb') as injrepfile:
        return PyPDF2.PdfReader(injrepfile).pages[0].extract_text()


# The layouts printed before expected_cols, each as (columns, area, column boundaries, row gap)
_EARLY_LAYOUTS = [
    (_constants.expected_cols1819, _constants.area_params1819, _constants.cols_params1819,
     _constants.rowgap_params1819),
    (_constants.expected_cols1920_a, _constants.area_params1920_a, _constants.cols_params1920_a,
     _constants.rowgap_params1920_a),
    (_constants.expected_cols1920_b, _constants.area_params1920_b, _constants.cols_params1920_b,
     _constants.rowgap_params1920_b),
    (_constants.expected_cols1920_c, _constants.area_params1920_c, _constants.cols_params1920_c,
     _constants.rowgap_params1920_c),
]


def _early_layout(headpg_text: str) -> tuple | None:
    """
    The layout a report printed before expected_cols is read with, told by the header line on its first page:
    (columns, area, column boundaries, row gap). None for a report whose first page prints no such header.
    One layout's header can begin with another's, so the longest header printed is the report's.
    :param headpg_text: text of the first pg of the pdf
    """
    printed = ''.join(_normalize_cols([headpg_text]))
    printed_layouts = [layout for layout in _EARLY_LAYOUTS if ''.join(_normalize_cols(layout[0])) in printed]
    return max(printed_layouts, key=lambda layout: len(''.join(layout[0])), default=None)


_FFILL_COLS = ['Game Date', 'Game Time', 'Matchup', 'Team']
# What a team's row prints in place of players, in the first column after Player Name that is not a status
_TEAMROW_TEXTS = ['NOT YET SUBMITTED', 'ALL PLAYERS AVAILABLE']


def _build_injrep(tables: list, numpgs: int, rowgap: float, expcols: list = _constants.expected_cols) -> pd.DataFrame:
    """
    Rebuild the report's rows from where each printed line sits on the page. A row's wrapped Reason lines sit
    around its Player Name line, closer together than the gap between rows, so consecutive lines no more than
    rowgap apart belong to one row. A row prints one Current Status; a Player Name wrapped onto two lines sits
    around it. A line that cannot be placed raises rather than joining a neighbour's row.
    :param tables: tabula tables read with output_format='json', one per page, in page order
    :param numpgs: number of pages in the pdf
    :param rowgap: largest gap between the tops of consecutive lines of one row (_constants.rowgap_params*)
    :param expcols: columns of the report's layout (_constants.expected_cols*)
    """
    if len(tables) != numpgs:
        raise DataValidationError(f"Expected one table per page ({numpgs} pages), got {len(tables)}.")
    pages = [_pagelines(table, pgnum, expcols) for pgnum, table in enumerate(tables, start=1)]
    if not pages[0]:
        raise DataValidationError("No text found on page 1.")
    _validate_headers(pd.DataFrame(columns=pages[0][0][1]), expcols)
    idx_player = expcols.index('Player Name')
    idx_status = expcols.index('Current Status')
    idx_reason = expcols.index('Reason')

    records = []
    for pgnum, lines in enumerate(pages, start=1):
        rowlines = [line for line in lines if not _is_headerline(line[1], expcols)]
        for grpnum, group in enumerate(_group_lines(rowlines, rowgap)):
            if sum(1 for _, texts in group if texts[idx_status]) > 1:
                raise DataValidationError(f"Two players in one row: {_describe_group(group, pgnum)}")
            record = _group_record(group)
            if record[idx_player] is not None or _is_teamrow(record, expcols):
                records.append(record)
            elif (grpnum == 0 and _is_reasononly(record, idx_reason) and records
                  and records[-1][idx_player] is not None):
                # A row split by a page break: its last lines head the next page
                records[-1] = _append_reason(records[-1], record[idx_reason], idx_reason)
            else:
                raise DataValidationError(f"Line belongs to no row: {_describe_group(group, pgnum)}")

    df_injrep = pd.DataFrame(records, columns=expcols)
    df_injrep[_FFILL_COLS] = df_injrep[_FFILL_COLS].ffill()
    return df_injrep


def _pagelines(table: dict, pgnum: int, expcols: list) -> list:
    """
    A page's printed lines as (top, cell texts), top to bottom; a line with no text is skipped.
    """
    lines = []
    for row in table['data']:
        if len(row) != len(expcols):
            raise DataValidationError(
                f"Page {pgnum}: a line has {len(row)} cells, expected {len(expcols)}.")
        texts = [str(cell['text']).strip() for cell in row]
        tops = [cell['top'] for cell, text in zip(row, texts) if text]
        if tops:
            lines.append((min(tops), texts))
    return sorted(lines, key=lambda line: line[0])


def _group_lines(lines: list, rowgap: float) -> list:
    """
    Split a page's lines into rows wherever the gap between consecutive line tops exceeds rowgap.
    """
    groups = []
    for line in lines:
        if groups and line[0] - groups[-1][-1][0] <= rowgap:
            groups[-1].append(line)
        else:
            groups.append([line])
    return groups


def _group_record(group: list) -> tuple:
    """
    One row's cells: each column's texts, top to bottom, joined by a space (None if the column is empty).
    """
    return tuple(' '.join(texts[idx] for _, texts in group if texts[idx]) or None
                 for idx in range(len(group[0][1])))


def _is_teamrow(record: tuple, expcols: list) -> bool:
    idx_text = expcols.index('Category' if 'Category' in expcols else 'Reason')
    return (record[expcols.index('Player Name')] is None and record[expcols.index('Current Status')] is None and
            str(record[idx_text]).casefold() in [text.casefold() for text in _TEAMROW_TEXTS])


def _is_reasononly(record: tuple, idx_reason: int) -> bool:
    return record[idx_reason] is not None and all(
        cell is None for idx, cell in enumerate(record) if idx != idx_reason)


def _append_reason(record: tuple, text: str, idx_reason: int) -> tuple:
    reason = text if record[idx_reason] is None else record[idx_reason] + ' ' + text
    return record[:idx_reason] + (reason,) + record[idx_reason + 1:]


def _describe_group(group: list, pgnum: int) -> str:
    return f"page {pgnum}, " + '; '.join(f"top {top:.1f} {[text for text in texts if text]}" for top, texts in group)


def _normalize_cols(cols) -> list:
    return [re.sub(r'[\W_]+', '', str(colx).strip().lower()) for colx in cols]


def _is_headerline(texts: list, expcols: list) -> bool:
    return _normalize_cols(texts) == _normalize_cols(expcols)


def _validate_headers(df_headpg: pd.DataFrame, expcols: list = _constants.expected_cols):
    pg1cols_norm = _normalize_cols(df_headpg.columns)
    expcols_norm = _normalize_cols(expcols)
    if pg1cols_norm == expcols_norm:
        return True
    else:
        unexp_inds = [ind for ind, (x, y) in enumerate(zip(pg1cols_norm, expcols_norm)) if x != y]
        unexp_cols = df_headpg.columns[unexp_inds].tolist()
        raise DataValidationError(f"Incompatible column headers present: {unexp_cols}")

