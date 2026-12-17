import z3

from notebook import declare, init, trans


def test_initial_state_is_synchronized():
    state = declare(0)
    solver = z3.Solver()
    solver.add(init(state))
    assert solver.check() == z3.sat


def test_declared_state_has_required_variables():
    state = declare(7)
    assert {"master", "clock1", "clock2", "miss1", "miss2", "sync1", "sync2", "label"} <= set(state)


def test_transition_composition_accepts_a_transition_model():
    source = declare(0)
    target = declare(1)
    relation = trans(source, target)
    assert isinstance(relation, z3.BoolRef)
