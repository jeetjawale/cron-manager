import { createContext, useContext, useState, useEffect } from 'react'
import axios from 'axios'
import { logoutUser } from '../api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token,       setToken]       = useState(localStorage.getItem('cm_token'))
  const [user,        setUser]        = useState(localStorage.getItem('cm_user'))
  const [role,        setRole]        = useState(localStorage.getItem('cm_role') || 'user')
  const [permissions, setPermissions] = useState(
    JSON.parse(localStorage.getItem('cm_permissions') || '[]')
  )
  const [onboarded, setOnboarded] = useState(
    localStorage.getItem('cm_onboarded') === '1'
  )
  const [loading, setLoading] = useState(true)
  const [theme,   setTheme]   = useState(localStorage.getItem('cm_theme') || 'dark')

  useEffect(() => {
    if (token) axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
    else delete axios.defaults.headers.common['Authorization']
    setLoading(false)
  }, [token])

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('cm_theme', theme)
  }, [theme])

  const login = (tok, username, userRole = 'user', perms = [], isOnboarded = false) => {
    localStorage.setItem('cm_token',       tok)
    localStorage.setItem('cm_user',        username)
    localStorage.setItem('cm_role',        userRole)
    localStorage.setItem('cm_permissions', JSON.stringify(perms))
    localStorage.setItem('cm_onboarded',   isOnboarded ? '1' : '0')
    axios.defaults.headers.common['Authorization'] = `Bearer ${tok}`
    setToken(tok)
    setUser(username)
    setRole(userRole)
    setPermissions(perms)
    setOnboarded(isOnboarded)
  }

  const logout = async () => {
    try {
      await logoutUser()
    } catch { /* ignore — token blacklist best effort */ }
    localStorage.removeItem('cm_token')
    localStorage.removeItem('cm_user')
    localStorage.removeItem('cm_role')
    localStorage.removeItem('cm_permissions')
    localStorage.removeItem('cm_onboarded')
    delete axios.defaults.headers.common['Authorization']
    setToken(null); setUser(null); setRole('user')
    setPermissions([]); setOnboarded(false)
  }

  const markOnboarded = () => {
    localStorage.setItem('cm_onboarded', '1')
    setOnboarded(true)
  }

  const can         = (permission) => permissions.includes(permission)
  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark')

  return (
    <AuthContext.Provider value={{
      token, user, role, permissions, can,
      onboarded, markOnboarded,
      login, logout, loading, theme, toggleTheme
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)