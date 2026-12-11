// CoSDL Neo4j Constraints and Indexes (idempotent)
CREATE CONSTRAINT doc_id_unique IF NOT EXISTS
FOR (d:Document) REQUIRE d.id IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT entity_id_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;

CREATE CONSTRAINT claim_id_unique IF NOT EXISTS
FOR (c:Claim) REQUIRE c.id IS UNIQUE;

CREATE INDEX doc_label_idx IF NOT EXISTS
FOR (d:Document) ON (d.benchmark_label);

CREATE INDEX claim_status_idx IF NOT EXISTS
FOR (c:Claim) ON (c.evidence_status);
