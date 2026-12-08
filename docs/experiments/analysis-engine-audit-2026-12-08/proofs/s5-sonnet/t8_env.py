import tempfile
from engine import envkeys
d=tempfile.mkdtemp(); p=d+"/e"
open(p,"w").write('ALPACA_API_KEY="abc#1"\nALPACA_API_SECRET=sec # c\nexport APCA_API_KEY_ID=zz\nOTHER=1\n')
print(envkeys.read_env_file(p))
print(envkeys.resolve({"APCA_API_KEY_ID":"a","ALPACA_API_SECRET":"b"}))
print(envkeys.resolve({"APCA_API_KEY_ID":"a ","APCA_API_SECRET_KEY":"b"}))
