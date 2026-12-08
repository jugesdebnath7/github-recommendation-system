# # src/github_recommender/guardrails/training_guardrails.py


# """
# Training data guardrails for GitHub repository and user data.

# Validates extracted production data before forwarding it to
# feature engineering and feature selection.

# This module performs read-only validation. It does not clean,
# transform, normalize, deduplicate, or modify extracted records.
# """

# from __future__ import annotations

# import logging
# import re
# from datetime import date, datetime
# from typing import Any, TypeAlias

# from github_recommender.core.constants import (
#     REPOSITORY_MODEL,
#     USER_MODEL,
# )
# from github_recommender.guardrails.validation_report import (
#     ValidationIssue,
#     ValidationReport,
#     ValidationSeverity,
# )


# logger = logging.getLogger(__name__)


# Record: TypeAlias = dict[str, Any]
# ExtractedData: TypeAlias = dict[str, list[Record]]
# PreprocessingResult: TypeAlias = dict[str, ExtractedData]


# class TrainingGuardrails:
#     """Validate production data before feature engineering."""

#     REQUIRED_ENTITIES = frozenset({
#         "repositories",
#         "users",
#     })

#     # Resolve differences between the existing plural
#     # configuration names and singular mapper resource names.
#     TABLE_ALIASES = {
#         "topics": "topic",
#         "languages": "language",
#         "contributors": "contributor",
#         "commits": "commit",
#         "releases": "release",
#         "branches": "branch",
#         "tags": "tag",
#         "issues": "issue",
#         "pull_requests": "pull_request",
#         "forks": "fork",
#         "events": "event",
#         "followers": "follower",
#         "gists": "gist",
#         "organizations": "organization",
#         "received_events": "received_event",
#         "repositories": "user_repository",
#     }

#     REPOSITORY_TABLES = REPOSITORY_MODEL
#     USER_TABLES = USER_MODEL

#     # Required field contracts derived from the mapper outputs.
#     REQUIRED_COLUMNS = {
#         "repository": {
#             "id", "owner", "name", "full_name",
#             "description", "visibility", "default_branch",
#             "language", "stars_count", "forks_count",
#             "watchers_count", "open_issues_count",
#             "fork", "archived", "disabled",
#         },
#         "branch": {
#             "repo_id", "name", "commit_sha", "protected",
#         },
#         "commit": {
#             "sha", "repo_id", "message", "author_id",
#             "author_login", "committer_id",
#             "committer_login", "authored_at",
#             "committed_at", "html_url",
#         },
#         "contributor": {
#             "repo_id", "user_id", "login",
#             "contributions", "type",
#         },
#         "fork": {
#             "repo_id", "fork_id", "owner_id",
#             "owner_login", "created_at",
#         },
#         "issue": {
#             "id", "number", "repo_id", "title",
#             "body", "state", "user_id", "user_login",
#             "created_at", "updated_at", "closed_at",
#             "comments", "html_url",
#         },
#         "language": {
#             "repo_id", "language",
#         },
#         "pull_request": {
#             "id", "number", "repo_id", "title",
#             "body", "state", "user_id", "user_login",
#             "created_at", "updated_at", "closed_at",
#             "merged_at", "html_url",
#         },
#         "readme": {
#             "repo_id", "content",
#         },
#         "release": {
#             "id", "repo_id", "tag_name", "name",
#             "body", "draft", "prerelease",
#             "author_id", "author_login", "created_at",
#             "published_at", "html_url",
#         },
#         "tag": {
#             "repo_id", "tag_name", "commit_sha", "created_at",
#         },
#         "topic": {
#             "repo_id", "topic",
#         },
#         "user": {
#             "id", "node_id", "login", "avatar_url",
#             "html_url", "type", "site_admin",
#         },
#         "event": {
#             "id", "type", "actor_id", "actor_login",
#             "repo_id", "repo_name", "payload", "created_at",
#         },
#         "follower": {
#             "user_id", "login", "id", "node_id",
#             "avatar_url", "gravatar_id", "url",
#             "html_url", "followers_url", "following_url",
#             "gists_url", "starred_url",
#             "subscriptions_url", "organizations_url",
#             "repos_url", "events_url",
#             "received_events_url", "type", "site_admin",
#         },
#         "following": {
#             "user_id", "login", "id", "node_id",
#             "avatar_url", "gravatar_id", "url",
#             "html_url", "followers_url", "following_url",
#             "gists_url", "starred_url",
#             "subscriptions_url", "organizations_url",
#             "repos_url", "events_url",
#             "received_events_url", "type", "site_admin",
#         },
#         "gist": {
#             "id", "node_id", "url", "html_url",
#             "git_pull_url", "git_push_url", "forks_url",
#             "commits_url", "comments_url", "comments",
#             "public", "description", "files", "owner",
#             "created_at", "updated_at", "truncated",
#         },
#         "organization": {
#             "login", "id", "node_id", "avatar_url",
#             "gravatar_id", "url", "html_url",
#         },
#         "profile": {
#             "login", "id", "node_id", "avatar_url",
#             "gravatar_id", "url", "html_url",
#             "followers_url", "following_url",
#             "gists_url", "starred_url",
#             "subscriptions_url", "organizations_url",
#             "repos_url", "events_url",
#             "received_events_url", "type", "site_admin",
#             "name", "company", "blog", "location",
#             "email", "hireable", "bio",
#             "twitter_username", "public_repos",
#             "public_gists", "followers", "following",
#             "created_at", "updated_at",
#         },
#         "received_event": {
#             "user_id", "id", "type", "actor_id",
#             "actor_login", "actor_url", "repo_id",
#             "repo_name", "repo_url", "created_at",
#         },
#         "starred": {
#             "user_id", "id", "node_id", "name",
#             "full_name", "private", "owner",
#             "html_url", "description", "fork", "url",
#         },
#         "user_repository": {
#             "user_id", "id", "node_id", "name",
#             "full_name", "private", "owner",
#             "html_url", "description", "fork", "url",
#         },
#     }

#     NON_NEGATIVE_INTEGER_FIELDS = {
#         "stars_count",
#         "forks_count",
#         "watchers_count",
#         "open_issues_count",
#         "contributions",
#         "comments",
#         "number",
#         "public_repos",
#         "public_gists",
#         "followers",
#         "following",
#     }

#     BOOLEAN_FIELDS = {
#         "fork",
#         "archived",
#         "disabled",
#         "protected",
#         "site_admin",
#         "private",
#         "public",
#         "draft",
#         "prerelease",
#         "truncated",
#         "hireable",
#     }

#     IDENTIFIER_FIELDS = {
#         "id",
#         "repo_id",
#         "user_id",
#         "fork_id",
#         "owner_id",
#         "author_id",
#         "committer_id",
#         "actor_id",
#     }

#     TIMESTAMP_FIELDS = {
#         "created_at",
#         "updated_at",
#         "authored_at",
#         "committed_at",
#         "closed_at",
#         "merged_at",
#         "published_at",
#     }

#     TEXT_FIELDS = {
#         "login",
#         "name",
#         "full_name",
#         "node_id",
#         "sha",
#         "commit_sha",
#         "language",
#         "topic",
#         "visibility",
#         "state",
#         "type",
#     }

#     SECRET_PATTERNS = (
#         re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
#         re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
#         re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
#         re.compile(
#             r"-----BEGIN (?:RSA |EC |OPENSSH )?"
#             r"PRIVATE KEY-----"
#         ),
#     )

#     def __init__(self) -> None:
#         """Initialize the training guardrails."""
#         pass



#     @classmethod
#     def _canonical_table_name(
#         cls,
#         table_name: str,
#     ) -> str:
#         """Resolve a table name to its canonical resource name."""
#         return cls.TABLE_ALIASES.get(
#             table_name,
#             table_name,
#         )

#     @classmethod
#     def _expected_tables(
#         cls,
#         entity: str,
#     ) -> set[str]:
#         """Return canonical expected table names."""
#         configured_tables = (
#             cls.REPOSITORY_TABLES
#             if entity == "repositories"
#             else cls.USER_TABLES
#         )

#         return {
#             cls._canonical_table_name(table)
#             for table in configured_tables
#         }

#     @staticmethod
#     def _add_result(
#         report: ValidationReport,
#         passed: bool,
#         code: str,
#         message: str,
#         severity: ValidationSeverity = ValidationSeverity.ERROR,
#         entity: str | None = None,
#         table: str | None = None,
#         field: str | None = None,
#         record_index: int | None = None,
#     ) -> None:
#         """Record an individual validation outcome."""
#         report.add_check(passed)

#         if not passed:
#             report.add_issue(
#                 ValidationIssue(
#                     code=code,
#                     message=message,
#                     severity=severity,
#                     entity=entity,
#                     table=table,
#                     field=field,
#                     record_index=record_index,
#                 )
#             )

#     def validate_data(
#         self,
#         data: PreprocessingResult,
#     ) -> ValidationReport:
#         """Validate extracted production data.

#         Args:
#             data: Extracted repository and user data.

#         Returns:
#             Structured validation report.

#         Notes:
#             This method does not modify the supplied data.
#             Blocking errors prevent downstream feature engineering.
#         """
#         logger.info(
#             "Starting training data guardrail validation."
#         )

#         report = ValidationReport()

#         try:
#             if not self._validate_structure(data, report):
#                 logger.error(
#                     "Training data failed structural validation."
#                 )
#                 return report

#             self._validate_tables(data, report)
#             self._validate_records(data, report)
#             self._validate_schema(data, report)

#             # Remaining validation stages are implemented
#             # in Parts 3 and 4.

#         except Exception:
#             logger.exception(
#                 "Unexpected error during training data validation."
#             )
#             raise

#         if report.is_valid:
#             logger.info(
#                 "Training data validation passed. "
#                 "%d checks executed, %d warnings.",
#                 report.total_checks,
#                 len(report.warnings),
#             )
#         else:
#             logger.error(
#                 "Training data validation failed. "
#                 "%d errors, %d warnings.",
#                 len(report.errors),
#                 len(report.warnings),
#             )

#         return report

#     def _validate_structure(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> bool:
#         """Validate the overall preprocessing result structure."""

#         if not isinstance(data, dict):
#             self._add_result(
#                 report,
#                 False,
#                 "INVALID_DATA_STRUCTURE",
#                 "Preprocessing result must be a dictionary.",
#             )
#             return False

#         self._add_result(
#             report,
#             True,
#             "VALID_DATA_STRUCTURE",
#             "Preprocessing result is a dictionary.",
#         )

#         for entity in self.REQUIRED_ENTITIES:
#             valid = (
#                 entity in data
#                 and isinstance(data[entity], dict)
#             )

#             self._add_result(
#                 report,
#                 valid,
#                 "INVALID_ENTITY_STRUCTURE",
#                 f"Entity '{entity}' is missing or invalid.",
#                 entity=entity,
#             )

#         return all(
#             entity in data
#             and isinstance(data[entity], dict)
#             for entity in self.REQUIRED_ENTITIES
#         )

#     def _validate_tables(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate configured table availability."""

#         for entity in self.REQUIRED_ENTITIES:
#             actual_tables = {
#                 self._canonical_table_name(table)
#                 for table in data[entity]
#             }

#             expected_tables = self._expected_tables(entity)

#             for table in sorted(expected_tables):
#                 self._add_result(
#                     report,
#                     table in actual_tables,
#                     "MISSING_REQUIRED_TABLE",
#                     f"Required table '{table}' is missing.",
#                     entity=entity,
#                     table=table,
#                 )

#             for table in sorted(
#                 actual_tables - expected_tables
#             ):
#                 self._add_result(
#                     report,
#                     False,
#                     "UNEXPECTED_TABLE",
#                     f"Unexpected table '{table}' found.",
#                     severity=ValidationSeverity.WARNING,
#                     entity=entity,
#                     table=table,
#                 )

#     def _validate_records(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate table collections and individual records."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 valid_table = isinstance(records, list)

#                 self._add_result(
#                     report,
#                     valid_table,
#                     "INVALID_TABLE_RECORDS",
#                     f"Table '{table_name}' must contain a list.",
#                     entity=entity,
#                     table=canonical,
#                 )

#                 if not valid_table:
#                     continue

#                 for index, record in enumerate(records):
#                     self._add_result(
#                         report,
#                         isinstance(record, dict),
#                         "INVALID_RECORD_TYPE",
#                         "Extracted record must be a dictionary.",
#                         entity=entity,
#                         table=canonical,
#                         record_index=index,
#                     )

#     def _validate_schema(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate record fields against mapper contracts."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 required_columns = self.REQUIRED_COLUMNS.get(
#                     canonical
#                 )

#                 if required_columns is None:
#                     continue

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     missing_columns = (
#                         required_columns - record.keys()
#                     )

#                     self._add_result(
#                         report,
#                         not missing_columns,
#                         "MISSING_REQUIRED_COLUMNS",
#                         (
#                             "Record is missing required columns: "
#                             f"{', '.join(sorted(missing_columns))}."
#                         ),
#                         entity=entity,
#                         table=canonical,
#                         record_index=index,
#                     )

# def _validate_identifiers(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate identifier fields."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field in self.IDENTIFIER_FIELDS:
#                         if field not in record:
#                             continue

#                         value = record[field]

#                         # GitHub identifiers are integer IDs.
#                         valid = (
#                             value is None
#                             or (
#                                 isinstance(value, int)
#                                 and not isinstance(value, bool)
#                                 and value > 0
#                             )
#                         )

#                         self._add_result(
#                             report,
#                             valid,
#                             "INVALID_IDENTIFIER",
#                             (
#                                 f"Field '{field}' must contain "
#                                 "a positive integer or None."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )

#     def _validate_numeric_fields(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate non-negative numeric fields."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field in self.NON_NEGATIVE_INTEGER_FIELDS:
#                         if field not in record:
#                             continue

#                         value = record[field]

#                         valid = (
#                             value is None
#                             or (
#                                 isinstance(value, int)
#                                 and not isinstance(value, bool)
#                                 and value >= 0
#                             )
#                         )

#                         self._add_result(
#                             report,
#                             valid,
#                             "INVALID_NUMERIC_VALUE",
#                             (
#                                 f"Field '{field}' must contain "
#                                 "a non-negative integer or None."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )

#     def _validate_boolean_fields(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate Boolean fields."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field in self.BOOLEAN_FIELDS:
#                         if field not in record:
#                             continue

#                         value = record[field]

#                         valid = (
#                             value is None
#                             or isinstance(value, bool)
#                         )

#                         self._add_result(
#                             report,
#                             valid,
#                             "INVALID_BOOLEAN_VALUE",
#                             (
#                                 f"Field '{field}' must contain "
#                                 "a Boolean or None."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )

#     def _validate_timestamps(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate timestamp field types."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field in self.TIMESTAMP_FIELDS:
#                         if field not in record:
#                             continue

#                         value = record[field]

#                         valid = (
#                             value is None
#                             or isinstance(
#                                 value,
#                                 (datetime, date),
#                             )
#                             or (
#                                 isinstance(value, str)
#                                 and bool(value.strip())
#                                 and self._is_valid_iso_timestamp(
#                                     value
#                                 )
#                             )
#                         )

#                         self._add_result(
#                             report,
#                             valid,
#                             "INVALID_TIMESTAMP",
#                             (
#                                 f"Field '{field}' must contain "
#                                 "a valid ISO timestamp, date, "
#                                 "datetime, or None."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )

#     @staticmethod
#     def _is_valid_iso_timestamp(value: str) -> bool:
#         """Check whether a string represents an ISO timestamp."""

#         try:
#             datetime.fromisoformat(
#                 value.replace("Z", "+00:00")
#             )
#             return True

#         except ValueError:
#             return False

#     def _validate_text_fields(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate known textual field types."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field in self.TEXT_FIELDS:
#                         if field not in record:
#                             continue

#                         value = record[field]

#                         valid = (
#                             value is None
#                             or isinstance(value, str)
#                         )

#                         self._add_result(
#                             report,
#                             valid,
#                             "INVALID_TEXT_VALUE",
#                             (
#                                 f"Field '{field}' must contain "
#                                 "a string or None."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )

#  def _validate_secrets(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Detect potential credentials in extracted data."""

#         for entity in self.REQUIRED_ENTITIES:
#             for table_name, records in data[entity].items():
#                 canonical = self._canonical_table_name(
#                     table_name
#                 )

#                 if not isinstance(records, list):
#                     continue

#                 for index, record in enumerate(records):
#                     if not isinstance(record, dict):
#                         continue

#                     for field, value in record.items():
#                         if not isinstance(value, str):
#                             continue

#                         contains_secret = any(
#                             pattern.search(value)
#                             for pattern in self.SECRET_PATTERNS
#                         )

#                         self._add_result(
#                             report,
#                             not contains_secret,
#                             "POTENTIAL_SECRET_DETECTED",
#                             (
#                                 "Potential credential detected "
#                                 f"in field '{field}'."
#                             ),
#                             entity=entity,
#                             table=canonical,
#                             field=field,
#                             record_index=index,
#                         )



#     def _validate_relationships(
#         self,
#         data: PreprocessingResult,
#         report: ValidationReport,
#     ) -> None:
#         """Validate relationships between extracted records."""

#         repository_data = data["repositories"]
#         user_data = data["users"]

#         repository_records = repository_data.get(
#             "repository",
#             [],
#         )

#         user_records = user_data.get(
#             "user",
#             [],
#         )

#         if not isinstance(repository_records, list):
#             return

#         if not isinstance(user_records, list):
#             return

#         repository_ids = {
#             record["id"]
#             for record in repository_records
#             if isinstance(record, dict)
#             and isinstance(record.get("id"), int)
#             and not isinstance(record.get("id"), bool)
#         }

#         user_ids = {
#             record["id"]
#             for record in user_records
#             if isinstance(record, dict)
#             and isinstance(record.get("id"), int)
#             and not isinstance(record.get("id"), bool)
#         }

#         # Repository child resources.
#         repository_child_tables = {
#             "branch",
#             "commit",
#             "contributor",
#             "fork",
#             "issue",
#             "language",
#             "pull_request",
#             "readme",
#             "release",
#             "tag",
#             "topic",
#         }

#         for table_name, records in repository_data.items():
#             canonical = self._canonical_table_name(
#                 table_name
#             )

#             if canonical not in repository_child_tables:
#                 continue

#             if not isinstance(records, list):
#                 continue

#             for index, record in enumerate(records):
#                 if not isinstance(record, dict):
#                     continue

#                 repo_id = record.get("repo_id")

#                 if repo_id is None:
#                     continue

#                 valid = repo_id in repository_ids

#                 self._add_result(
#                     report,
#                     valid,
#                     "BROKEN_REPOSITORY_REFERENCE",
#                     (
#                         f"Repository reference '{repo_id}' "
#                         "does not exist in extracted "
#                         "repository records."
#                     ),
#                     entity="repositories",
#                     table=canonical,
#                     field="repo_id",
#                     record_index=index,
#                 )

#         # User child resources.
#         user_child_tables = {
#             "follower",
#             "following",
#             "received_event",
#             "starred",
#             "user_repository",
#         }

#         for table_name, records in user_data.items():
#             canonical = self._canonical_table_name(
#                 table_name
#             )

#             if canonical not in user_child_tables:
#                 continue

#             if not isinstance(records, list):
#                 continue

#             for index, record in enumerate(records):
#                 if not isinstance(record, dict):
#                     continue

#                 user_id = record.get("user_id")

#                 if user_id is None:
#                     continue

#                 valid = user_id in user_ids

#                 self._add_result(
#                     report,
#                     valid,
#                     "BROKEN_USER_REFERENCE",
#                     (
#                         f"User reference '{user_id}' "
#                         "does not exist in extracted "
#                         "user records."
#                     ),
#                     entity="users",
#                     table=canonical,
#                     field="user_id",
#                     record_index=index,
#                 )

#         # Contributor relationships.
#         contributors = repository_data.get(
#             "contributors",
#             repository_data.get("contributor", []),
#         )

#         if isinstance(contributors, list):
#             for index, record in enumerate(contributors):
#                 if not isinstance(record, dict):
#                     continue

#                 user_id = record.get("user_id")

#                 if user_id is None:
#                     continue

#                 self._add_result(
#                     report,
#                     user_id in user_ids,
#                     "BROKEN_CONTRIBUTOR_USER_REFERENCE",
#                     (
#                         f"Contributor user reference '{user_id}' "
#                         "does not exist in extracted user records."
#                     ),
#                     entity="repositories",
#                     table="contributor",
#                     field="user_id",
#                     record_index=index,
#                 )
