# SYNTHETIC ONLY - invented toy ranges, not yudi, not real-device evidence
import json,subprocess,sys,copy,pathlib
base={"source":"SYNTHETIC toy","dram":[["0x10000000","0x40000000"]],
"reserved":[{"name":"toy_res","base":"0x10000000","size":"0x1000000","no_map":True}],
"payload":{"fdt":["0x20000000","0x100000"],"initrd":["0x21000000","0x22000000"]},
"framebuffer":["0x30000000","0x1000000"],"fd":["0x28000000","0x2000000"],
"proposed":{"pool_base":"0x14000000","pool_size":"0x4000000","stack_size":"0x40000","sp_stack_base":"0x13000000","sp_stack_size":"0x40000"},
"conventional_rows":[{"name":"heap","base":"0x14000000","size":"0x4000000"},{"name":"ram","base":"0x23000000","size":"0x1000000"}]}
cases=[]
def run(name,d,exp):
 p=pathlib.Path('/tmp/e6syn.json');p.write_text(json.dumps(d))
 r=subprocess.run([sys.executable,'e6_check.py','--runtime',str(p)],capture_output=True,text=True)
 print(name,'rc=',r.returncode,'expected',exp);print(r.stdout.strip())
 cases.append(r.returncode==exp)
run('clean',base,0)
d=copy.deepcopy(base);d['proposed']['pool_base']="0x10800000";d['conventional_rows']=[base['conventional_rows'][1]];run('pool-x-reserved',d,1)
d=copy.deepcopy(base);del d['reserved'];run('missing-reserved',d,1)
d=copy.deepcopy(base);d['conventional_rows'][1]['base']="0x21800000";run('row-x-initrd',d,1)
d=copy.deepcopy(base);d['proposed']['sp_stack_base']="0x60000000";run('sp-outside-dram',d,1)
print(f"synthetic {sum(cases)}/{len(cases)}")
sys.exit(0 if all(cases) else 1)
