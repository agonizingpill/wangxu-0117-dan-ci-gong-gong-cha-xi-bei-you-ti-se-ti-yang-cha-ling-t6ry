CREATE TABLE glaze_families (
    code TEXT PRIMARY KEY,
    label TEXT NOT NULL
);
CREATE TABLE glaze_editions (
    family TEXT NOT NULL REFERENCES glaze_families(code),
    revision INTEGER NOT NULL CHECK(revision>0),
    chart_ref TEXT NOT NULL UNIQUE,
    PRIMARY KEY(family,revision)
);
CREATE TABLE spare_cups (
    code TEXT PRIMARY KEY,
    family TEXT NOT NULL,
    glaze_revision INTEGER NOT NULL,
    physical_mark TEXT NOT NULL UNIQUE,
    lightness REAL NOT NULL,
    a_axis REAL NOT NULL,
    b_axis REAL NOT NULL,
    height_mm REAL NOT NULL,
    finish TEXT NOT NULL CHECK(finish IN ('matte','gloss')),
    status TEXT NOT NULL CHECK(status IN ('stock','checked_out','quarantine')),
    FOREIGN KEY(family,glaze_revision) REFERENCES glaze_editions(family,revision)
);
CREATE TABLE tea_settings (
    code TEXT PRIMARY KEY,
    label TEXT NOT NULL
);
CREATE TABLE display_vacancies (
    setting TEXT REFERENCES tea_settings(code),
    code TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK(revision>0),
    family TEXT NOT NULL REFERENCES glaze_families(code),
    lightness REAL NOT NULL,
    a_axis REAL NOT NULL,
    b_axis REAL NOT NULL,
    height_mm REAL NOT NULL,
    finish TEXT NOT NULL CHECK(finish IN ('matte','gloss')),
    delta_limit REAL NOT NULL CHECK(delta_limit>0),
    height_limit REAL NOT NULL CHECK(height_limit>0),
    intake_ref TEXT NOT NULL UNIQUE,
    PRIMARY KEY(setting,code)
);
CREATE TABLE vacancy_history (
    setting TEXT NOT NULL,
    vacancy TEXT NOT NULL,
    revision INTEGER NOT NULL,
    note TEXT NOT NULL,
    PRIMARY KEY(setting,vacancy,revision),
    FOREIGN KEY(setting,vacancy) REFERENCES display_vacancies(setting,code)
);
CREATE TABLE candidate_snapshots (
    code TEXT PRIMARY KEY,
    setting TEXT NOT NULL,
    vacancy TEXT NOT NULL,
    vacancy_revision INTEGER NOT NULL,
    glaze_revision INTEGER NOT NULL,
    results TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    FOREIGN KEY(setting,vacancy) REFERENCES display_vacancies(setting,code)
);
CREATE TABLE cup_holds (
    code TEXT PRIMARY KEY,
    snapshot TEXT NOT NULL REFERENCES candidate_snapshots(code),
    cup TEXT NOT NULL REFERENCES spare_cups(code),
    expires_at INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    prepared_by TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('reserved','expired','cancelled','collected','returned'))
);
CREATE UNIQUE INDEX one_live_cup ON cup_holds(cup) WHERE state IN ('reserved','collected');
CREATE TABLE counter_witnesses (
    hold TEXT PRIMARY KEY REFERENCES cup_holds(code),
    cup_mark TEXT NOT NULL,
    witnessed_glaze INTEGER NOT NULL,
    receipt TEXT NOT NULL UNIQUE,
    note TEXT NOT NULL
);
CREATE TABLE display_releases (
    code TEXT PRIMARY KEY,
    hold TEXT NOT NULL UNIQUE REFERENCES cup_holds(code),
    proof TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    signed_at INTEGER NOT NULL
);
CREATE TABLE cup_returns (
    hold TEXT PRIMARY KEY REFERENCES cup_holds(code),
    receipt TEXT NOT NULL UNIQUE,
    condition TEXT NOT NULL CHECK(condition IN ('intact','damaged')),
    recorded_at INTEGER NOT NULL
);
CREATE TABLE stock_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cup TEXT NOT NULL REFERENCES spare_cups(code),
    action TEXT NOT NULL,
    version INTEGER NOT NULL,
    note TEXT NOT NULL,
    observed_at INTEGER NOT NULL
);
-- Counter intake of cracked cups: one row per observed crack at the counter,
-- linked back to the original custody chain (hold/release/return receipt).
CREATE TABLE inspection_crack_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_code TEXT NOT NULL UNIQUE,
    cup TEXT NOT NULL REFERENCES spare_cups(code),
    hold TEXT REFERENCES cup_holds(code),
    release TEXT REFERENCES display_releases(code),
    return_receipt TEXT,
    session_code TEXT NOT NULL,
    observed_at INTEGER NOT NULL,
    morphology TEXT NOT NULL,
    cause_code TEXT NOT NULL CHECK(cause_code IN ('thermal_shock','glaze_defect','impact','unknown')),
    cause_note TEXT NOT NULL,
    reported_by TEXT NOT NULL
);
-- Append-only marks on an original order (or an unaccepted advice) after a
-- recomputation. The original release proof and ranking snapshot are never
-- rewritten; this table records the recalculated preference beside the order.
CREATE TABLE recalc_annotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annotation_code TEXT NOT NULL UNIQUE,
    target_kind TEXT NOT NULL CHECK(target_kind IN ('release','advice')),
    target_ref TEXT NOT NULL,
    setting TEXT NOT NULL,
    vacancy TEXT,
    original_snapshot TEXT NOT NULL,
    original_top_cup TEXT,
    original_fingerprint TEXT NOT NULL,
    recalc_method TEXT NOT NULL CHECK(recalc_method IN ('fresh_rank','shortlist_recheck')),
    recalc_snapshot TEXT,
    recalc_top_cup TEXT,
    recalc_fingerprint TEXT NOT NULL,
    changed INTEGER NOT NULL CHECK(changed IN (0,1)),
    detail TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
