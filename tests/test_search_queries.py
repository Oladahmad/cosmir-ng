from config.search_queries import SEARCH_QUERIES, all_discovery_groups


def test_each_discovery_group_has_at_least_one_seed_query() -> None:
    assert set(all_discovery_groups()) == {"Yoruba", "English", "Nigerian Pidgin", "Igbo", "Hausa", "Other Nigerian languages"}
    assert all(queries for queries in SEARCH_QUERIES.values())
