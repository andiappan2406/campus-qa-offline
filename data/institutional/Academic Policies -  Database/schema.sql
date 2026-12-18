CREATE TABLE documents (
  doc_id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
  version TEXT NOT NULL, effective_date TEXT NOT NULL, summary TEXT NOT NULL,
  data_source TEXT NOT NULL DEFAULT 'synthetic-illustrative'
);
CREATE TABLE parents (
  parent_id TEXT PRIMARY KEY,                -- citation id, e.g. policy:attendance_policy:sec2
  doc_id TEXT NOT NULL REFERENCES documents(doc_id),
  section_no TEXT NOT NULL, heading TEXT NOT NULL, text TEXT NOT NULL, position INTEGER NOT NULL,
  UNIQUE (doc_id, section_no)
);
CREATE TABLE children (
  child_id TEXT PRIMARY KEY,                 -- e.g. policy:attendance_policy:sec2#c1
  parent_id TEXT NOT NULL REFERENCES parents(parent_id),
  seq INTEGER NOT NULL, text TEXT NOT NULL,
  UNIQUE (parent_id, seq)
);
CREATE VIRTUAL TABLE children_fts USING fts5(text, heading, tokenize='porter unicode61');
CREATE INDEX idx_parents_doc ON parents(doc_id);
CREATE INDEX idx_children_parent ON children(parent_id);
CREATE VIEW v_policy_sections AS
SELECT p.parent_id, d.doc_id, d.title, d.category, p.section_no, p.heading, p.text
FROM parents p JOIN documents d ON d.doc_id = p.doc_id;
