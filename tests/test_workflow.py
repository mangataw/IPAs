import shutil
import tempfile
import unittest
from pathlib import Path

from tools.config import ROOT
from tools.workflow import git,publish


class WorkflowTests(unittest.TestCase):
    def test_contention_retry_and_no_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            remote, local = folder/"origin.git", folder/"runner"
            git(folder,"init","--bare","--initial-branch=main",str(remote))
            git(folder,"clone",str(remote),str(local))
            (local/"config").mkdir()
            shutil.copy(ROOT/"config/source.json",local/"config/source.json")
            git(local,"config","user.name","Local test")
            git(local,"config","user.email","test@example.invalid")
            git(local,"add","config/source.json")
            git(local,"commit","-m","initial configuration")
            git(local,"push","origin","main")
            visited = []
            def competing(work,env):
                visited.append(work)
                if len(visited) == 1:
                    (local/"first-app.txt").write_text("first release")
                    git(local,"add","first-app.txt")
                    git(local,"commit","-m","concurrent first release")
                    git(local,"push","origin","main")
                (work/"README.md").write_text("both" if (work/"first-app.txt").exists() else "second")
                return ["README.md"],[]
            publish(local,{},competing)
            self.assertEqual(len(visited),2)
            self.assertEqual(git(remote,"show","main:README.md").stdout,"both")
            head = git(remote,"rev-parse","main").stdout
            publish(local,{},competing)
            self.assertEqual(git(remote,"rev-parse","main").stdout,head)
            publish(local,{"SYNC_PREVIEW":"true"},competing)
            self.assertEqual(git(remote,"rev-parse","main").stdout,head)
