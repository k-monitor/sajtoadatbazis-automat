"""baseline

Creates the autokmdb_* tables as they are in production, so that
`alembic upgrade head` can build them on an empty database. Tables of the
KMDB itself (users, news_*, ...) are not ours: they are assumed to exist,
and autokmdb_news.mod_id has a foreign key to users.user_id.

Every table is created with IF NOT EXISTS, so on a database that already has
them (production, or a copy made before alembic was introduced) this
revision changes nothing.

The definitions come from `SHOW CREATE TABLE` on production (2026-12-08).
The indexes that later revisions create are left out here, so that every
index has exactly one revision creating it:
  - idx_news_status_date        314429f90f8b
  - idx_news_heatmap            43850950510d
  - idx_news_grouped_lookup     4d51a0c5689d
  - idx_news_positive_negative  4d51a0c5689d

The DDL has to run on both MySQL 5.5 and 8.0:
  - charset utf8 (an alias of utf8mb3 on both); prefix indexes of 255
    characters fit the 767 byte limit of MySQL 5.5 with it.
  - cre_time and article_date default to the zero timestamp, which the
    strict/NO_ZERO_DATE sql_mode of MySQL 8 rejects: env.py drops the
    zero-date modes for the migration session (allow_zero_dates).
  - only mod_time defaults to CURRENT_TIMESTAMP, as MySQL 5.5 allows just
    one such column per table.

Revision ID: e7aee212c233
Revises:
Create Date: 2026-05-01 15:40:20.556488

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e7aee212c233'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# In creation order: autokmdb_news_groups references autokmdb_news.
TABLES = [
    """
    CREATE TABLE IF NOT EXISTS autokmdb_news (
        id int NOT NULL AUTO_INCREMENT,
        news_id int DEFAULT NULL,
        source int NOT NULL,
        source_url varchar(512) NOT NULL,
        clean_url varchar(512) NOT NULL,
        newspaper_name varchar(512) NOT NULL,
        newspaper_id int NOT NULL,
        text mediumtext,
        title varchar(512) DEFAULT NULL,
        author varchar(512) DEFAULT NULL,
        description varchar(1024) DEFAULT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        skip_reason int DEFAULT NULL,
        processing_step int NOT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        negative_reason int DEFAULT NULL,
        is_paywalled int DEFAULT NULL,
        category int DEFAULT NULL,
        article_date timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        group_id int DEFAULT NULL,
        PRIMARY KEY (id),
        KEY idx_news_sorting (source, article_date),
        KEY fk_mod_id (mod_id),
        KEY idx_news_url (clean_url(255)),
        KEY idx_articles_by_day_general (article_date, newspaper_id, processing_step, annotation_label, classification_label, skip_reason),
        KEY idx_articles_by_day_positive (processing_step, annotation_label, article_date, newspaper_id),
        KEY idx_articles_by_day_negative (processing_step, annotation_label, article_date, newspaper_id),
        KEY idx_articles_by_day_todo (classification_label, processing_step, annotation_label, skip_reason, article_date, newspaper_id),
        KEY idx_articles_by_day_dates (article_date, newspaper_id),
        KEY idx_autokmdb_news_processing_annotation (processing_step, annotation_label, negative_reason),
        KEY idx_autokmdb_news_newspaper_date (newspaper_id, article_date),
        KEY idx_autokmdb_news_source_url_search (source_url(150)),
        CONSTRAINT fk_mod_id FOREIGN KEY (mod_id) REFERENCES users (user_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_news_groups (
        group_id int NOT NULL,
        autokmdb_news_id int NOT NULL,
        is_main tinyint(1) NOT NULL,
        PRIMARY KEY (group_id, autokmdb_news_id),
        UNIQUE KEY unique_article_per_group (autokmdb_news_id),
        KEY idx_news_groups_news (autokmdb_news_id),
        KEY idx_news_groups_group (group_id),
        CONSTRAINT fk_news_to_groups FOREIGN KEY (autokmdb_news_id) REFERENCES autokmdb_news (id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=latin1
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_persons (
        id int NOT NULL AUTO_INCREMENT,
        autokmdb_news_id int DEFAULT NULL,
        person_name varchar(512) DEFAULT NULL,
        person_id int DEFAULT NULL,
        found_name varchar(512) NOT NULL,
        found_position int NOT NULL,
        name varchar(512) NOT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        PRIMARY KEY (id),
        KEY idx_persons_news_id (autokmdb_news_id),
        KEY idx_autokmdb_persons_id (id),
        KEY idx_persons_covering (autokmdb_news_id, id, name(255), person_id, person_name(255), classification_score, classification_label, annotation_label, found_name(255), found_position),
        KEY idx_autokmdb_persons_annotation_update (id, annotation_label)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_institutions (
        id int NOT NULL AUTO_INCREMENT,
        autokmdb_news_id int DEFAULT NULL,
        institution_name varchar(512) DEFAULT NULL,
        institution_id int DEFAULT NULL,
        found_name varchar(512) NOT NULL,
        found_position int NOT NULL,
        name varchar(512) NOT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        PRIMARY KEY (id),
        KEY idx_institutions_news_id (autokmdb_news_id),
        KEY idx_autokmdb_institutions_id (id),
        KEY idx_institutions_covering (autokmdb_news_id, id, name(255), institution_id, institution_name(255), classification_score, classification_label, annotation_label, found_name(255), found_position),
        KEY idx_autokmdb_institutions_annotation_update (id, annotation_label)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_places (
        id int NOT NULL AUTO_INCREMENT,
        autokmdb_news_id int DEFAULT NULL,
        place_name varchar(512) DEFAULT NULL,
        place_id int DEFAULT NULL,
        found_name varchar(512) NOT NULL,
        found_position int NOT NULL,
        name varchar(512) NOT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        PRIMARY KEY (id),
        KEY idx_places_news_id (autokmdb_news_id),
        KEY idx_autokmdb_places_id (id),
        KEY idx_places_covering (autokmdb_news_id, id, name(255), place_id, place_name(255), classification_score, classification_label, annotation_label, found_name(255), found_position),
        KEY idx_autokmdb_places_annotation_update (id, annotation_label)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_others (
        id int NOT NULL AUTO_INCREMENT,
        autokmdb_news_id int NOT NULL,
        other_id int NOT NULL,
        name varchar(512) NOT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        PRIMARY KEY (id),
        KEY idx_others_news_id (autokmdb_news_id),
        KEY idx_others_article_join (autokmdb_news_id, id),
        KEY idx_others_covering (autokmdb_news_id, id, name(255), other_id, classification_score, classification_label, annotation_label)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_files (
        id int NOT NULL AUTO_INCREMENT,
        autokmdb_news_id int NOT NULL,
        files_id int NOT NULL,
        name varchar(512) NOT NULL,
        classification_score double DEFAULT NULL,
        classification_label int DEFAULT NULL,
        annotation_label int DEFAULT NULL,
        cre_time timestamp NOT NULL DEFAULT '0000-00-00 00:00:00',
        mod_time timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        mod_id int DEFAULT NULL,
        version_number int NOT NULL,
        PRIMARY KEY (id),
        KEY idx_files_news_id (autokmdb_news_id),
        KEY idx_files_article_join (autokmdb_news_id, id),
        KEY idx_files_covering (autokmdb_news_id, id, name(255), files_id, classification_score, classification_label, annotation_label)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
    """
    CREATE TABLE IF NOT EXISTS autokmdb_keyword_synonyms (
        id int NOT NULL AUTO_INCREMENT,
        synonym varchar(255) DEFAULT NULL,
        name varchar(255) DEFAULT NULL,
        db_id int DEFAULT NULL,
        PRIMARY KEY (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8
    """,
]


def upgrade() -> None:
    """Create the autokmdb_* tables that do not exist yet."""
    for ddl in TABLES:
        op.execute(ddl)


def downgrade() -> None:
    raise NotImplementedError(
        "Downgrade not supported: it would drop the tables holding all of the "
        "processed articles. Drop them by hand if that is really wanted."
    )
