export type Doctor = {id:number;nombre:string;especialidad:string}
export type Appointment = {id:number;paciente_nombre:string;paciente_email:string;medico_id:number;medico_nombre:string;especialidad:string;fecha:string;hora:string;estado:string}
async function request<T>(path:string, init?:RequestInit):Promise<T>{
 const response=await fetch(path,{...init,headers:{'Content-Type':'application/json',...(init?.headers||{})}})
 const body=await response.json().catch(()=>({}))
 if(!response.ok) throw new Error(body.detail||'No fue posible completar la operación.')
 return body as T
}
export const api={
 doctors:(specialty='')=>request<Doctor[]>('/api/medicos'+(specialty?'?especialidad='+encodeURIComponent(specialty):'')),
 availability:(doctorId:number,date:string)=>request<{medico_id:number;fecha:string;horarios_disponibles:string[]}>('/api/citas/disponibilidad?medico_id='+doctorId+'&fecha='+date),
 appointments:()=>request<Appointment[]>('/api/citas'),
 book:(data:{paciente_nombre:string;paciente_email:string;medico_id:number;fecha:string;hora:string})=>request<Appointment&{notificacion_enviada:boolean}>('/api/citas/reservar',{method:'POST',body:JSON.stringify(data)})
}
