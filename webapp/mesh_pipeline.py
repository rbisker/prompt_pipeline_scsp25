import logging
import os
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)



filter_prompt = PromptTemplate(
    input_variables=["post"],
    template="""
You are an analyst reviewing military field reports.

Determine if the post below is about a drone or counter-UAS system.

Post:
"{post}"

Respond with only "yes" or "no".
"""
)

mesh_prompt_template = PromptTemplate(
    input_variables=["post"],
    template="""
You are generating a 3D modeling prompt for a game engine.

From the following military field report, extract a clear, concise description of a drone or anti-drone system suitable for 3D model generation.

Post:
"{post}"

Respond with just the description, like:
"a quadcopter drone with four rotors, a thermal camera, and blinking IR strobes"
"""
)

primary_model = os.getenv("OPENROUTER_MODEL", "google/gemini-4-hydrogen")

llm = ChatOpenAI(
    model=primary_model,
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
    reasoning_effort="minimal",
    use_responses_api=False,
    extra_body={
        "models": [
            primary_model,              # 1st: uses Google AI Studio BYOK credits
            "google/gemini-3.8-flash",  # 2nd: ALSO uses Google AI Studio BYOK credits
            "openai/gpt-5-nano",        # 3rd: falls back to OpenRouter balance
        ],
    },
)
 # Create RunnableSequences
relevance_chain = filter_prompt | llm
mesh_prompt_chain = mesh_prompt_template | llm 

# OpenRouter logger
def _log_openrouter_details(result, step: str) -> None:
    meta = result.response_metadata
    logger.info(
        "%s | model=%s | tokens=%s",
        step,
        meta.get("model_name"),
        meta.get("token_usage", {}).get("total_tokens"),
    )


def filter_relevant_posts(posts):
    relevant = []
    for post in posts:
        result = relevance_chain.invoke({"post": post["text"]})
        _log_openrouter_details(result, "Filter step")
        if result.content.strip().lower() == "yes":
            relevant.append(post)
    return relevant



def generate_mesh_prompt(posts):
    prompts = []
    for post in posts:
        result = mesh_prompt_chain.invoke({"post": post["text"]})
        _log_openrouter_details(result, "Mesh Prompt Creation step")
        prompt_text = result.content.strip()

        prompts.append({
            "prompt": prompt_text,
            "image": post.get("image")  # Carry over the image if available
        })

    return prompts
