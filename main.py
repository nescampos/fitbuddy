import logging
import os
from dotenv import load_dotenv
from vision_agents.core import Agent, Runner, User, ServeOptions
from vision_agents.core.agents import AgentLauncher
from vision_agents.plugins import getstream, openai, deepgram
from fastapi import FastAPI
from vision_agents.core.turn_detection.events import TurnStartedEvent, TurnEndedEvent


load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


app = FastAPI(
    title="Personal Trainer Agent Server",
    description="Custom agent server for personal trainers with video and audio interaction",
    version="1.0.0",
)

config = {
    "MAX_CONCURRENT_SESSIONS": int(os.environ.get("MAX_CONCURRENT_SESSIONS", 5)),
    "MAX_SESSIONS_PER_CALL": int(os.environ.get("MAX_SESSIONS_PER_CALL", 1)),
    "MAX_SESSION_DURATION_SECONDS": int(os.environ.get("MAX_SESSION_DURATION_SECONDS", 3600)),
    "AGENT_IDLE_TIMEOUT": int(os.environ.get("AGENT_IDLE_TIMEOUT", 120)),
}




async def create_agent(**kwargs) -> Agent:
    agent = Agent(
        edge=getstream.Edge(),  # use stream for edge video transport
        agent_user=User(name="AI personal trainer", id="personal_trainer_agent"),
        instructions="Read @personal_trainer.md",  # read the personal trainer markdown instructions
        llm=openai.Realtime(),
        stt=deepgram.STT(),
        tts=deepgram.TTS()
    )

    @agent.events.subscribe
    async def on_interruption(event: TurnStartedEvent):
        if event.participant and event.participant.user_id != "agent":
            logger.info(f"User {event.participant.user_id} interrupted the agent")
            metrics.increment("user_interruptions")

    @agent.events.subscribe
    async def on_turn_complete(event: TurnEndedEvent):
        if event.participant and event.participant.user_id != "agent":
            logger.info(f"User finished speaking (duration: {event.duration_ms}ms)")

    return agent

async def join_call(agent: Agent, call_type: str, call_id: str, **kwargs) -> None:
    call = await agent.create_call(call_type, call_id)

    # join the call and open a demo env
    async with agent.join(call):
        # all LLMs support a simple_response method and a more advanced native method (so you can always use the latest LLM features)
        await agent.llm.simple_response(
            text="Say hi and explain what you can do. After the user does their posture to make exercise offer helpful feedback."
        )
        # Gemini's native API is available here
        # agent.llm.send_realtime_input(text="Hello world")
        await agent.finish()  # run till the call ends


if __name__ == "__main__":
    Runner(AgentLauncher(create_agent=create_agent, join_call=join_call, 
            max_concurrent_sessions=config["MAX_CONCURRENT_SESSIONS"],
            max_sessions_per_call=config["MAX_SESSIONS_PER_CALL"],
            max_session_duration_seconds=config["MAX_SESSION_DURATION_SECONDS"],
            agent_idle_timeout=config["AGENT_IDLE_TIMEOUT"]), 
            serve_options=ServeOptions(fast_api=app)).cli()
