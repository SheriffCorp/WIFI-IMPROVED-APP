import { useEffect, useState } from 'react'
import api from '../services/api'

export default function AuthImage({ src, alt, className }) {
  const [objectUrl, setObjectUrl] = useState(null)

  useEffect(() => {
    if (!src) {
      setObjectUrl(null)
      return undefined
    }

    let active = true
    let currentUrl = null
    const requestPath = src.startsWith('/api/v1/') ? src.slice('/api/v1'.length) : src
    api.get(requestPath, { responseType: 'blob' })
      .then((response) => {
        if (!active) return
        currentUrl = URL.createObjectURL(response.data)
        setObjectUrl(currentUrl)
      })
      .catch(() => {
        if (active) setObjectUrl(null)
      })

    return () => {
      active = false
      if (currentUrl) URL.revokeObjectURL(currentUrl)
    }
  }, [src])

  if (!objectUrl) return null
  return <img src={objectUrl} alt={alt} className={className} />
}
