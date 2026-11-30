from careerlens_jobs.hashing import calculate_payload_hash


def test_identical_payloads():
    job_a = {"id": 123, "title": "Data Scientist"}
    job_b = {"id": 123, "title": "Data Scientist"}

    assert calculate_payload_hash(job_a) == calculate_payload_hash(job_b)


def test_different_key_order():
    job_a = {"id": 123, "title": "Data Scientist"}
    job_b = {"title": "Data Scientist", "id": 123}

    assert calculate_payload_hash(job_a) == calculate_payload_hash(job_b)


def test_modified_payload():
    job_a = {"id": 123, "salary": 30000}
    job_b = {"id": 123, "salary": 35000}

    assert calculate_payload_hash(job_a) != calculate_payload_hash(job_b)


def test_nested_payload_change():
    job_a = {"id": 123, "company": {"name": "Company A"}}
    job_b = {"id": 123, "company": {"name": "Company B"}}

    assert calculate_payload_hash(job_a) != calculate_payload_hash(job_b)


def test_hash_length():
    job = {"id": 123}

    assert len(calculate_payload_hash(job)) == 64