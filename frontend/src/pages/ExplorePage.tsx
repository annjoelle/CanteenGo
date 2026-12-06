import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { errorMessage, useGetCategoriesQuery, useGetStallsQuery } from '../api/apiSlice'
import { SearchIcon } from '../components/Icons'
import { StallCard } from '../components/StallCard'
import { ErrorState, Loading } from '../components/States'

export function ExplorePage() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const stalls = useGetStallsQuery()
  const categories = useGetCategoriesQuery()
  const sweetTooth = stalls.data?.find((s) => s.slug === 'sweet-tooth')

  const onSearch = (e: FormEvent) => {
    e.preventDefault()
    navigate(q.trim() ? `/menu?q=${encodeURIComponent(q.trim())}` : '/menu')
  }

  return (
    <div className="page">
      <p className="eyebrow">Your school canteen</p>
      <h1 className="title">Make the most of your break.</h1>

      <form className="search" role="search" onSubmit={onSearch}>
        <label htmlFor="explore-search" className="visually-hidden">
          Search food or stalls
        </label>
        <SearchIcon />
        <input
          id="explore-search"
          type="search"
          placeholder="Search food or stalls"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </form>

      <div className="chips" aria-label="Browse by category">
        <Link to="/menu" className="chip chip--active">
          All stalls
        </Link>
        {categories.data?.map((c) => (
          <Link key={c.id} to={`/menu?category=${c.slug}`} className="chip">
            {c.name}
          </Link>
        ))}
      </div>

      <section className="promo" aria-labelledby="promo-title">
        <div>
          <p className="promo__eyebrow">Sweet time favourite</p>
          <h2 id="promo-title" className="promo__title">
            A sweet little pick-me-up.
          </h2>
          {sweetTooth && (
            <Link to={`/stalls/${sweetTooth.id}`} className="promo__link">
              Explore Sweet Tooth →
            </Link>
          )}
        </div>
        <span className="promo__art" aria-hidden="true">
          🍧
        </span>
      </section>

      <section aria-labelledby="stalls-title">
        <div className="section-head">
          <h2 id="stalls-title">Choose a stall</h2>
          <Link to="/map" className="link">
            View map
          </Link>
        </div>
        {stalls.isLoading && <Loading label="Loading stalls…" />}
        {stalls.error && <ErrorState message={errorMessage(stalls.error)} onRetry={stalls.refetch} />}
        <ul className="stack" role="list">
          {stalls.data?.map((s) => (
            <li key={s.id}>
              <StallCard stall={s} />
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
