import { createContext, useContext, useState, useEffect } from 'react'
import axios from 'axios'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken]   = useState(localStorage.getItem('cm_token'))
  const [user, setUser]     = useState(localStorage.getItem('cm_user'))
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
    } else {
      delete axios.defaults.headers.common['Authorization']
    }
    setLoading(false)
  }, [token])

  const login = (tok, username) => {
    localStorage.setItem('cm_token', tok)
    localStorage.setItem('cm_user', username)
    axios.defaults.headers.common['Authorization'] = `Bearer ${tok}`
    setToken(tok); setUser(username)
  }

  const logout = () => {
    localStorage.removeItem('cm_token')
    localStorage.removeItem('cm_user')
    delete axios.defaults.headers.common['Authorization']
    setToken(null); setUser(null)
  }

  return (
    <AuthContext.Provider value={{ token, user, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)