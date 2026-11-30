export type Doctor = {id:number;nombre:string;especialidad:string}
export type Appointment = {id:number;paciente_nombre:string;paciente_email:string;medico_id:number;medico_nombre:string;especialidad:string;fecha:string;hora:string;estado:string}
export type User = {id:number;nombre:string;email:string;rol:'PACIENTE'|'MEDICO'|'ADMIN';activo?:number;creado_en?:string}
export type AdminDoctor = Doctor & {email:string|null;usuario_id:number|null;activo:number}
export type Patient = {id:number;nombre:string;email:string;activo:number;creado_en:string;total_citas:number;ultima_cita:string|null}
export type RecordItem = {id:number;paciente_nombre:string;paciente_email:string|null;tipo_sangre:string;alergias:string;antecedentes:string;ultima_consulta:string}
export type Settings = {nombre_clinica:string;telefono:string;email_contacto:string;direccion:string;duracion_cita_minutos:number;hora_inicio:string;hora_fin:string}
export type AuthResponse = {access_token:string;token_type:string;user:User}
async function request<T>(path:string, init?:RequestInit):Promise<T>{
 const token=sessionStorage.getItem('medisync_token')
 const response=await fetch(path,{...init,headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{}),...(init?.headers||{})}})
 const body=await response.json().catch(()=>({}))
 if(!response.ok) throw new Error(body.detail||'No fue posible completar la operación.')
 return body as T
}
export const api={
 login:(email:string,password:string)=>request<AuthResponse>('/api/auth/login',{method:'POST',body:JSON.stringify({email,password})}),
 register:(nombre:string,email:string,password:string)=>request<AuthResponse>('/api/auth/register',{method:'POST',body:JSON.stringify({nombre,email,password})}),
 me:()=>request<User>('/api/auth/me'),
 doctors:(specialty='')=>request<Doctor[]>('/api/medicos'+(specialty?'?especialidad='+encodeURIComponent(specialty):'')),
 availability:(doctorId:number,date:string)=>request<{medico_id:number;fecha:string;horarios_disponibles:string[]}>('/api/citas/disponibilidad?medico_id='+doctorId+'&fecha='+date),
 appointments:()=>request<Appointment[]>('/api/citas'),
 book:(data:{paciente_nombre:string;paciente_email:string;medico_id:number;fecha:string;hora:string})=>request<Appointment&{notificacion_enviada:boolean}>('/api/citas/reservar',{method:'POST',body:JSON.stringify(data)}),
 updateAppointment:(id:number,data:{medico_id:number;fecha:string;hora:string})=>request<Appointment>('/api/citas/'+id,{method:'PUT',body:JSON.stringify(data)}),
 cancelAppointment:(id:number)=>request<Appointment>('/api/citas/'+id,{method:'DELETE'}),
 adminDoctors:()=>request<AdminDoctor[]>('/api/admin/medicos'),
 createDoctor:(data:{nombre:string;email:string;password:string;especialidad:string})=>request<AdminDoctor>('/api/admin/medicos',{method:'POST',body:JSON.stringify(data)}),
 linkDoctorAccount:(id:number,data:{email:string;password:string})=>request<AdminDoctor>('/api/admin/medicos/'+id+'/cuenta',{method:'POST',body:JSON.stringify(data)}),
 setDoctorActive:(id:number,activo:boolean)=>request<{id:number;activo:boolean}>('/api/admin/medicos/'+id+'/estado?activo='+activo,{method:'PATCH'}),
 doctorPatients:()=>request<Patient[]>('/api/medico/pacientes'),
 doctorRecords:()=>request<RecordItem[]>('/api/medico/expedientes'),
 adminPatients:()=>request<Patient[]>('/api/admin/pacientes'),
 adminUsers:()=>request<User[]>('/api/admin/usuarios'),
 setUserActive:(id:number,activo:boolean)=>request<{id:number;activo:boolean}>('/api/admin/usuarios/'+id+'/estado?activo='+activo,{method:'PATCH'}),
 adminRecords:()=>request<RecordItem[]>('/api/admin/expedientes'),
 saveRecord:(data:Omit<RecordItem,'id'>)=>request<RecordItem>('/api/admin/expedientes',{method:'POST',body:JSON.stringify(data)}),
 adminSettings:()=>request<Settings>('/api/admin/configuracion'),
 saveSettings:(data:Settings)=>request<Settings>('/api/admin/configuracion',{method:'PUT',body:JSON.stringify(data)})
}
