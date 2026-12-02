import AppRoutes from './routes/AppRoutes'
import useHealth from './hooks/useHealth'

export default function App() {
  // One health check for the whole app; the layout shows it in the sidebar and header.
  const { health, connection, refresh } = useHealth()

  return <AppRoutes connection={connection} health={health} onRefreshHealth={() => refresh()} />
}
