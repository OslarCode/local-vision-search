DATABASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS indexed_folders (
    id TEXT PRIMARY KEY,

    absolute_path TEXT NOT NULL UNIQUE,

    recursive INTEGER NOT NULL
        CHECK (recursive IN (0, 1)),

    follow_symlinks INTEGER NOT NULL
        CHECK (
            follow_symlinks IN (0, 1)
        ),

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    last_indexed_at TEXT,

    image_count INTEGER
        NOT NULL
        DEFAULT 0
        CHECK (image_count >= 0),

    active INTEGER
        NOT NULL
        DEFAULT 1
        CHECK (active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS images (
    id TEXT PRIMARY KEY,

    folder_id TEXT NOT NULL,

    absolute_path TEXT
        NOT NULL
        UNIQUE,

    file_name TEXT NOT NULL,

    extension TEXT NOT NULL,

    format TEXT NOT NULL,

    mime_type TEXT NOT NULL,

    width INTEGER
        NOT NULL
        CHECK (width > 0),

    height INTEGER
        NOT NULL
        CHECK (height > 0),

    file_size_bytes INTEGER
        NOT NULL
        CHECK (
            file_size_bytes >= 0
        ),

    modified_at TEXT NOT NULL,

    modified_ns INTEGER NOT NULL,

    created_at TEXT,

    sha256 TEXT
        NOT NULL
        CHECK (
            length(sha256) = 64
        ),

    status TEXT NOT NULL,

    indexed_at TEXT,

    embedding_version TEXT,

    vector_id INTEGER,

    discovered_at TEXT NOT NULL,

    updated_at TEXT NOT NULL,

    FOREIGN KEY (folder_id)
        REFERENCES indexed_folders(id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS
idx_images_folder_id
ON images(folder_id);

CREATE INDEX IF NOT EXISTS
idx_images_sha256
ON images(sha256);

CREATE INDEX IF NOT EXISTS
idx_images_status
ON images(status);

CREATE INDEX IF NOT EXISTS
idx_images_modified_at
ON images(modified_at);

CREATE INDEX IF NOT EXISTS
idx_images_dimensions
ON images(width, height);

CREATE INDEX IF NOT EXISTS
idx_images_file_size
ON images(file_size_bytes);

CREATE UNIQUE INDEX IF NOT EXISTS
idx_images_vector_id
ON images(vector_id)
WHERE vector_id IS NOT NULL;
"""
