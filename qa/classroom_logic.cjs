// Offline interaction smoke test using a minimal DOM substitute. No external packages.
const vm = require('node:vm')
const assert = require('node:assert/strict')
const html = require('node:fs').readFileSync(require('node:path').join(__dirname,'../classroom/START.html'),'utf8')
const js = html.match(/<script>([\s\S]+?)<\/script>/)[1]
const ui = {}
function node(id){
  return ui[id] ??= {
    style:{}, focus(){},scrollIntoView(){},
    set innerHTML(value) {
      this.html = value
      this.buttons = [...value.matchAll(/data-([ik])="(\d+)"/g)].map(([,k,v])=>({dataset:{[k]:v},focus(){}}))
    },
    querySelectorAll(){return this.buttons}
  }
}
const ctx=vm.createContext({document:{getElementById:node},window:{print(){}},confirm:()=>true})
vm.runInContext(js,ctx,{timeout:1000})
const key=[1,2,0,1,2,0,1,2,0]
assert.equal(ui.nav.buttons.length,key.length)
ui.stage.buttons[0].onclick()
assert.match(ui.stage.html,/再試一次/)
ui.next.onclick()
ui.summary.onclick()
assert.match(ui.stage.html,/待完成/)
ui.return.onclick()
key.forEach((k,i)=>{
  assert.equal(ui.stage.buttons.length,3)
  ui.stage.buttons[k].onclick()
  assert.match(ui.stage.html,/完成　✓/)
  assert.equal(ui.count.textContent,(i+1)+' / 9')
  ui.next.onclick()
})
assert.match(ui.stage.html,/首次答對 8 \/ 9/)
assert.match(ui.stage.html,/全部完成/)
ui.print.onclick()
ui.again.onclick()
assert.equal(ui.count.textContent,'0 / 9')
console.log('PASS: 9 questions, feedback, retry, skip, resume, score and reset')

