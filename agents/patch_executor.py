import json
import paramiko
from pathlib import Path
import datetime, os
class PatchExecutor:
    def __init__(self, systems_file="data/mock_systems.json", mock_execution=False):
        self.systems = self._load_systems(systems_file)
        self.mock_execution = mock_execution
    
    def _load_systems(self, path):
        with open(Path(path), 'r') as f:
            return json.load(f)["systems"]
    
    def _execute_ssh(self, system, command):
        try:
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            key_path = os.path.expanduser(system["credentials"]["key_path"])

            client.connect(
                hostname=system["hostname"],
                username=system["credentials"]["user"],
                key_filename=key_path,
                port=system.get("port", 22)
            )

            stdin, stdout, stderr = client.exec_command(command)

            output = stdout.read().decode('utf-8')
            error = stderr.read().decode('utf-8')

            client.close()

            if error:
                return {"success": False, "error": error}
            return {"success": True, "output": output}

        except FileNotFoundError:
            return {"success": False, "error": f"SSH key not found at {key_path}"}
        except paramiko.AuthenticationException:
            return {"success": False, "error": "Authentication failed. Check your key and username."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _mock_execute_ssh(self, system, command):
        """Simulates an SSH command execution for testing without a live server."""
        print(f"--- MOCK SSH EXECUTION on {system['name']} ---")
        print(f"--- Command: {command} ---")

        # Simulate a successful command execution
        if "fail" not in command:
            output = f"Mock execution of '{command}' on {system['hostname']} successful.\n"
            output += "Linux mock-server 5.15.0-101-generic #111-Ubuntu SMP Tue Mar 26 13:24:48 UTC 2024 x86_64\n"
            return {"success": True, "output": output}
        else:
            # Simulate a failed command
            error = f"Mock failure executing '{command}' on {system['hostname']}.\n"
            error += "Command not found or permission denied.\n"
            return {"success": False, "error": error}

    def execute(self, patch_plan):
        results = {}
        log_dir = "data/execution_logs"
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f"{patch_plan.get('audit_id', 'unknown_audit')}_debug.log")

        with open(log_file, "w") as f:
            f.write(f"Execution started: {datetime.datetime.now()}\n")
            f.write(f"Mock execution mode: {self.mock_execution}\n\n")

            for patch in patch_plan.get("scheduled_patches", []):
                system_id = patch.get("target_system", {}).get("id")
                system = next((s for s in self.systems if s["id"] == system_id), None)

                if not system:
                    f.write(f"ERROR: System ID '{system_id}' not found in mock_systems.json\n")
                    continue

                f.write(f"--- Patching System: {system.get('name')} (ID: {system_id}) ---\n")

                command_to_execute = patch.get("actions", ["echo 'No action specified'"])[0]

                f.write(f"Executing command: '{command_to_execute}'\n")

                if self.mock_execution:
                    result = self._mock_execute_ssh(system, command_to_execute)
                else:
                    result = self._execute_ssh(system, command_to_execute)

                if result["success"]:
                    f.write(f"SUCCESS:\n{result['output']}\n")
                else:
                    f.write(f"ERROR:\n{result['error']}\n")

                results[f"{system_id}_{patch.get('cve_id', 'N/A')}"] = result
                f.write("\n")

            f.write(f"Execution finished: {datetime.datetime.now()}\n")

        return results