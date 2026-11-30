import {useState} from 'react'
import type {FormEvent,ReactNode} from 'react'
import {HeartPulse,LockKeyhole,Mail,UserRound,ArrowRight} from 'lucide-react'
import {api,type AuthResponse} from './api'

export default function AuthGate({children}:{children:ReactNode}){
 const [mode,setMode]=useState<'login'|'register'>('login')
 const [nombre,setNombre]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState('')
 const [error,setError]=useState(''),[busy,setBusy]=useState(false)
 const submit=async(e:FormEvent)=>{
  e.preventDefault();setError('')
  if(mode==='register'&&password!==confirm){setError('Las contraseñas no coinciden.');return}
  setBusy(true)
  try{
   const result:AuthResponse=mode==='login'?await api.login(email,password):await api.register(nombre,email,password)
   sessionStorage.setItem('medisync_token',result.access_token)
   sessionStorage.setItem('medisync_user',JSON.stringify(result.user))
   window.location.reload()
  }catch(err){setError(err instanceof Error?err.message:'No se pudo completar el acceso.')}finally{setBusy(false)}
 }
 if(sessionStorage.getItem('medisync_token')) return <>{children}</>
 return <div className="auth-shell"><section className="auth-visual"><div className="auth-brand"><img src="/medisync-logo.webp" alt="MediSync"/></div><div className="auth-message"><span>TECNOLOGÍA AL SERVICIO DE TU SALUD</span><h1>Tu bienestar,<br/>en buenas manos.</h1><p>Conectamos pacientes y profesionales para que cuidar de tu salud sea más sencillo.</p><div className="auth-orbit"><HeartPulse/></div></div><small>© 2026 MediSync · Sistema de Gestión Médica</small></section>
 <section className="auth-panel"><div className="auth-form-wrap"><div className="auth-mobile-brand"><img src="/medisync-logo.webp" alt="MediSync"/></div><span className="auth-eyebrow">{mode==='login'?'BIENVENIDO DE NUEVO':'ÚNETE A MEDISYNC'}</span><h2>{mode==='login'?'Inicia sesión':'Crea tu cuenta'}</h2><p>{mode==='login'?'Accede a tu espacio de atención médica.':'Regístrate como paciente para comenzar.'}</p>
 <form onSubmit={submit}>{mode==='register'&&<label>Nombre completo<div className="auth-input"><UserRound/><input required minLength={2} value={nombre} onChange={e=>setNombre(e.target.value)} placeholder="Tu nombre y apellido"/></div></label>}
 <label>Correo electrónico<div className="auth-input"><Mail/><input required type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="nombre@correo.com"/></div></label>
 <label>Contraseña<div className="auth-input"><LockKeyhole/><input required minLength={8} type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Mínimo 8 caracteres"/></div></label>
 {mode==='register'&&<label>Confirmar contraseña<div className="auth-input"><LockKeyhole/><input required minLength={8} type="password" value={confirm} onChange={e=>setConfirm(e.target.value)} placeholder="Repite tu contraseña"/></div></label>}
 {error&&<div className="auth-error">{error}</div>}
 <button className="auth-submit" disabled={busy}>{busy?'Procesando...':mode==='login'?'Iniciar sesión':'Crear cuenta'} <ArrowRight/></button></form>
 <div className="auth-switch">{mode==='login'?'¿Aún no tienes una cuenta?':'¿Ya tienes una cuenta?'} <button onClick={()=>{setMode(mode==='login'?'register':'login');setError('')}}>{mode==='login'?'Regístrate':'Inicia sesión'}</button></div>
 <div className="auth-note"><LockKeyhole/> Tus datos se almacenan de forma segura. El registro público crea cuentas de paciente.</div></div></section></div>
}
