import os
from configparser import ConfigParser

from dotenv import load_dotenv
# from langchain_anthropic import ChatAnthropic
# from langchain_google_genai import ChatGoogleGenerativeAI

# Import the necessary LangChain wrappers
from langchain_groq import ChatGroq

# from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

load_dotenv()


def get_llm(agent_name: str):
    config = ConfigParser()
    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(parent_dir, "config.ini")

    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Could not find config.ini at {config_path}")

    config.read(config_path)

    # Use fallback keyword argument and correct keys matching config.ini
    provider = config.get(f"{agent_name}-AGENT", "model_provider", fallback="").lower()
    model_name = config.get(f"{agent_name}-AGENT", "model_name", fallback=None)
    temp = config.getfloat(f"{agent_name}-AGENT", "temperature", fallback=0.7)
    api_key_name = config.get(f"{agent_name}-AGENT", "api_key_name", fallback=None)

    if api_key_name is None:
        raise ValueError(f"api_key_name not found in config.ini for {agent_name}-AGENT")

    # Provider Mapping
    providers = {
        "groq": lambda: ChatGroq(
            model_name=model_name, api_key=os.getenv(api_key_name), temperature=temp
        ),
        # "gemini": lambda: ChatGoogleGenerativeAI(
        #     model=model_name, google_api_key=os.getenv(api_key_name), temperature=temp
        # ),
        "openai": lambda: ChatOpenAI(
            model=model_name, api_key=os.getenv(api_key_name), temperature=temp
        ),
        #     "anthropic": lambda: ChatAnthropic(
        #         model_name=model_name, api_key=os.getenv(api_key_name), temperature=temp
        #     ),
        #     "ollama": lambda: ChatOllama(model=model_name, temperature=temp),
    }

    if provider not in providers:
        supported = ", ".join(providers.keys())
        raise ValueError(f"Unsupported provider: {provider}. Choose from: {supported}")

    return providers[provider]()


if __name__ == "__main__":
    print(get_llm("MASTER"))
