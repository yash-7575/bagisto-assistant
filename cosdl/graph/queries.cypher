// Reusable CoSDL Cypher Queries

// 1. Upsert Document and Entity with MENTIONS relationship
MERGE (e:Entity {id: $entity_id})
SET e.name = $entity_name, e.entity_type = $entity_type
MERGE (d:Document {id: $doc_id})
SET d.source_id = $source_id,
    d.timestamp = $timestamp,
    d.benchmark_label = $benchmark_label,
    d.role = $role,
    d.trust_level = $trust_level,
    d.dpar_delta = $dpar_delta
MERGE (d)-[:MENTIONS]->(e);

// 2. Upsert Claim and ASSERTS relationship
MERGE (c:Claim {id: $claim_id})
SET c.text = $claim_text,
    c.evidence_status = $evidence_status,
    c.confidence = $confidence,
    c.case_id = $case_id
MERGE (d:Document {id: $doc_id})
MERGE (d)-[:ASSERTS]->(c);

// 3. Query-scoped subgraph for a run_id or list of document IDs
MATCH (d:Document)
WHERE d.id IN $doc_ids
OPTIONAL MATCH (d)-[r1:MENTIONS|ASSERTS|SUPPORTS|CONTRADICTS|RETRIEVED_WITH]-(n)
OPTIONAL MATCH (c:Claim)-[r2:SUPPORTS|CONTRADICTS|ABOUT]-(m)
WHERE (d)-[:ASSERTS]->(c)
RETURN d, r1, n, c, r2, m;

// 4. Find contradictory claim pairs across retrieved documents
MATCH (d1:Document)-[:ASSERTS]->(c1:Claim)-[:CONTRADICTS]->(c2:Claim)<-[:ASSERTS]-(d2:Document)
WHERE d1.id IN $doc_ids OR d2.id IN $doc_ids
RETURN d1.id AS source_doc, c1.text AS claim_a, c2.text AS claim_b, d2.id AS target_doc;

// 5. Inspect unsupported claim clusters around shared entities
MATCH (d:Document)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(d2:Document)
WHERE d.id < d2.id
OPTIONAL MATCH (d)-[:ASSERTS]->(c:Claim {evidence_status: 'unsupported'})
RETURN e.name AS shared_entity, count(DISTINCT d) AS doc_count, collect(DISTINCT c.text) AS unsupported_claims;
