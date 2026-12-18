# doc: errors-outcome

# doc-begin
from ocx_sdk import ConfigUpdateArgs, Failed, Ocx, Success

ocx = Ocx.discover()
outcome = ocx.config_update(ConfigUpdateArgs(check=True))

match outcome:
    case Success(report=report):
        print(f"exit code 0, status: {report.status.value}")
    case Failed(report=report, exit_code=code):
        print(f"exit code {code.value}, status: {report.status.value}")
# doc-end

assert isinstance(outcome, Success), outcome
