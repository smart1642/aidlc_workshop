-- 0003 kg: graph nodes, edges and judgements (04-data-model.md 4.2, received 03 3.5).
CREATE TABLE kg.node (
  id            text PRIMARY KEY,
  label         text NOT NULL,
  props         jsonb NOT NULL DEFAULT '{}',
  valid_from    int,
  valid_to      int,
  doc_status    text,
  in_source     bool NOT NULL DEFAULT true,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at  timestamptz NOT NULL DEFAULT now(),
  run_id        text NOT NULL
);
CREATE TABLE kg.edge (
  id            text PRIMARY KEY,
  label         text NOT NULL,
  src           text NOT NULL,
  dst           text NOT NULL,
  props         jsonb NOT NULL DEFAULT '{}',
  how           text,
  source        text,
  confidence    real,
  evidence      text,
  draft         bool NOT NULL DEFAULT false,
  l3_status     text,
  valid_from    int,
  valid_to      int,
  in_source     bool NOT NULL DEFAULT true,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at  timestamptz NOT NULL DEFAULT now(),
  run_id        text NOT NULL
);
CREATE INDEX node_label_idx ON kg.node (label);
CREATE INDEX edge_src_label ON kg.edge (src, label);
CREATE INDEX edge_dst_label ON kg.edge (dst, label);
CREATE INDEX node_props_gin ON kg.node USING GIN (props);
CREATE TABLE kg.judgement (
  subject        text NOT NULL,
  object         text NOT NULL,
  kind           text NOT NULL,
  verdict        text NOT NULL,
  model          text,
  prompt_version text,
  run_id         text NOT NULL,
  ts             timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (subject, object, kind)
);
