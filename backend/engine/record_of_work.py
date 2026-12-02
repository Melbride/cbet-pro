
def build_record_of_work(learning_plan: dict) -> dict:
    """Turn a saved Learning Plan into Record of Work """
    rows = [{
        "outcome": lesson["learning_outcome"],
        "topic": lesson["topic"]
    } for lesson in learning_plan["lessons"]]
    return {
        "institution": learning_plan["institution"],
        "trainer_name": learning_plan["trainer_name"],
        "unit_title": learning_plan["unit_title"],
        "unit_code": learning_plan["unit_code"],
        "rows": rows,

}




