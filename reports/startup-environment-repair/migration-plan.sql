BEGIN;

-- Running upgrade a8b3d5f7c012 -> b903eaf18201

CREATE TABLE app.session_graphs (
    session_id UUID NOT NULL, 
    revision INTEGER NOT NULL, 
    document JSONB NOT NULL, 
    reviewed_seq BIGINT NOT NULL, 
    completed_rounds BIGINT NOT NULL, 
    reviewed_rounds BIGINT NOT NULL, 
    next_sync_round BIGINT NOT NULL, 
    missed_syncs INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_session_graphs PRIMARY KEY (session_id), 
    CONSTRAINT fk_session_graphs_session_id_sessions FOREIGN KEY(session_id) REFERENCES app.sessions (id) ON DELETE CASCADE
);

CREATE TABLE app.session_graph_receipts (
    session_id UUID NOT NULL, 
    request_id VARCHAR(256) NOT NULL, 
    digest VARCHAR(64) NOT NULL, 
    receipt JSONB NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    CONSTRAINT pk_session_graph_receipts PRIMARY KEY (session_id, request_id), 
    CONSTRAINT fk_session_graph_receipts_session_id_sessions FOREIGN KEY(session_id) REFERENCES app.sessions (id) ON DELETE CASCADE
);

INSERT INTO app.alembic_version (version_num) VALUES ('b903eaf18201') RETURNING app.alembic_version.version_num;

COMMIT;

