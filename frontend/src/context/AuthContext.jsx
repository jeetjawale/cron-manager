import { createContext, useContext, useState, useEffect } from 'react'
import axios from 'axios'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token,   setToken]   = useState(localStorage.getItem('cm_token'))
  const [user,    setUser]    = useState(localStorage.getItem('cm_user'))
  const [role,    setRole]    = useState(localStorage.getItem('cm_role') || 'user')
  const [loading, setLoading] = useState(true)
  const [theme,   setTheme]   = useState(localStorage.getItem('cm_theme') || 'dark')

  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
    } else {
      delete axios.defaults.headers.common['Authorization']
    }
    setLoading(false)
  }, [token])

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('cm_theme', theme)
  }, [theme])

  const login = (tok, username, userRole = 'user') => {
    localStorage.setItem('cm_token', tok)
    localStorage.setItem('cm_user',  username)
    localStorage.setItem('cm_role',  userRole)
    axios.defaults.headers.common['Authorization'] = `Bearer ${tok}`
    setToken(tok); setUser(username); setRole(userRole)
  }

  const logout = () => {
    localStorage.removeItem('cm_token')
    localStorage.removeItem('cm_user')
    localStorage.removeItem('cm_role')
    delete axios.defaults.headers.common['Authorization']
    setToken(null); setUser(null); setRole('user')
  }

  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark')

  return (
    <AuthContext.Provider value={{ token, user, role, login, logout, loading, theme, toggleTheme }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)