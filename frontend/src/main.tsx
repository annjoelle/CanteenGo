import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Provider } from 'react-redux'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { store } from './app/store'
import { Layout } from './components/Layout'
import { AccountPage } from './pages/AccountPage'
import { CartPage } from './pages/CartPage'
import { ExplorePage } from './pages/ExplorePage'
import { LoginPage } from './pages/LoginPage'
import { MapPage } from './pages/MapPage'
import { MenuPage } from './pages/MenuPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { OrdersPage } from './pages/OrdersPage'
import { StaffPage } from './pages/StaffPage'
import { StallPage } from './pages/StallPage'
import './styles/tokens.css'
import './styles/app.css'

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <ExplorePage /> },
      { path: 'menu', element: <MenuPage /> },
      { path: 'map', element: <MapPage /> },
      { path: 'stalls/:stallId', element: <StallPage /> },
      { path: 'cart', element: <CartPage /> },
      { path: 'orders', element: <OrdersPage /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'account', element: <AccountPage /> },
      { path: 'staff', element: <StaffPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Provider store={store}>
      <RouterProvider router={router} />
    </Provider>
  </StrictMode>,
)
