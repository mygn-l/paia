"""The user's agent: the poller (each source on its own timer), the scheduler (every minute), the developer queue and the
secretary queue (every 5 seconds), and the usage guard and the main session guard (every 5 minutes),
run together as one program, so it starts and stops as one."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import developer_queue  # noqa: E402
import main_session  # noqa: E402
import poller  # noqa: E402
import scheduler  # noqa: E402
import secretary_queue  # noqa: E402
import usage_guard  # noqa: E402

if __name__ == "__main__":
    common.run([*poller.parts(),
                ("developer queue", developer_queue.check, developer_queue.CHECK_INTERVAL),
                ("scheduler", scheduler.check, scheduler.CHECK_INTERVAL),
                ("secretary queue", secretary_queue.check, secretary_queue.CHECK_INTERVAL),
                ("usage guard", usage_guard.check, usage_guard.CHECK_INTERVAL),
                ("main session guard", main_session.check, main_session.CHECK_INTERVAL)])
