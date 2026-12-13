"""Sub-agentes especializados del equipo de ingeniería."""

from dev_team.sub_agents.business_analyst import business_analyst
from dev_team.sub_agents.devops import devops_engineer
from dev_team.sub_agents.junior_devs import junior_dev_1, junior_dev_2
from dev_team.sub_agents.parallel_squad import parallel_delivery_squad
from dev_team.sub_agents.qa_loop import qa_review_loop
from dev_team.sub_agents.senior_devs import senior_dev_1, senior_dev_2
from dev_team.sub_agents.tech_lead import tech_lead

__all__ = [
    "business_analyst",
    "devops_engineer",
    "junior_dev_1",
    "junior_dev_2",
    "parallel_delivery_squad",
    "qa_review_loop",
    "senior_dev_1",
    "senior_dev_2",
    "tech_lead",
]
