from aiogram.fsm.state import State, StatesGroup


class PlanningStates(StatesGroup):
    in_session = State()
