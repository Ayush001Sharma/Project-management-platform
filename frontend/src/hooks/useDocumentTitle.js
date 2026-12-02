import { useEffect } from 'react'

const APP_NAME = 'Project Management Platform'

/** Sets the browser tab title to "<title> · Project Management Platform". */
export function useDocumentTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} · ${APP_NAME}` : APP_NAME
  }, [title])
}
