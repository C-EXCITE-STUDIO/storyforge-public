// Each batch owns its own key. Only finish a step after the transaction commits.
export async function checkpoint(key,value){
  const db=await new Promise((resolve,reject)=>{
    const request=indexedDB.open('storyforge-longform',1)
    request.onupgradeneeded=()=>request.result.createObjectStore('jobs')
    request.onerror=()=>reject(request.error)
    request.onsuccess=()=>resolve(request.result)
  })
  try{
    return await new Promise((resolve,reject)=>{
      const tx=db.transaction('jobs',value===undefined?'readonly':'readwrite')
      const store=tx.objectStore('jobs')
      const request=value===undefined?store.get(key):store.put(JSON.stringify(value),key)
      tx.oncomplete=()=>resolve(value===undefined&&request.result?JSON.parse(request.result):null)
      tx.onabort=()=>reject(Error('本機進度寫入失敗，請立即另存工程'))
    })
  }finally{db.close()}
}
