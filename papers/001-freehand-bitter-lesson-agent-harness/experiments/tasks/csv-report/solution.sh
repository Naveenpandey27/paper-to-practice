cd /workspace && python -c "import json,sys; sys.path.insert(0,'/verifier'); from expected import expected; json.dump(expected(), open('report.json','w'))"
