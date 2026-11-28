import { useState, useEffect, useMemo } from "react";
import { getEvents, refreshEvents } from "../api/client.js";

const CATEGORIES = ["All", "Cultural", "Sports", "Technical", "Hackathon", "Workshops"];

export default function EventsPanel({ onSelectEvent }) {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");

  useEffect(() => {
    loadEvents();
  }, []);

  const loadEvents = async () => {
    setLoading(true);
    const data = await getEvents();
    setEvents(data.events || []);
    setLoading(false);
  };

  const handleRefresh = async () => {
    if (refreshing) return;
    setRefreshing(true);
    const data = await refreshEvents();
    setEvents(data.events || []);
    setRefreshing(false);
  };

  const filteredEvents = useMemo(() => {
    return events.filter((ev) => {
      const matchesCategory =
        selectedCategory === "All" ||
        (ev.category && ev.category.toLowerCase() === selectedCategory.toLowerCase());

      const q = searchQuery.toLowerCase().trim();
      if (!q) return matchesCategory;

      const titleMatch = ev.title?.toLowerCase().includes(q);
      const descMatch = ev.description?.toLowerCase().includes(q);
      const venueMatch = ev.venue?.toLowerCase().includes(q);
      const orgMatch = ev.organizer?.toLowerCase().includes(q);
      const tagsMatch = ev.tags?.some((t) => t.toLowerCase().includes(q));

      return matchesCategory && (titleMatch || descMatch || venueMatch || orgMatch || tagsMatch);
    });
  }, [events, selectedCategory, searchQuery]);

  return (
    <div className="events-panel">
      <div className="events-panel-header">
        <div className="events-title-area">
          <div className="events-title-row">
            <span className="events-icon" aria-hidden="true">🎪</span>
            <h3 className="events-heading">Campus Events</h3>
          </div>
          <span className="events-live-badge" title="Live sync with sbg.dau.ac.in">
            <span className="live-pulse" /> SBG Live
          </span>
        </div>

        <button
          className={`events-refresh-btn ${refreshing ? "spinning" : ""}`}
          onClick={handleRefresh}
          disabled={refreshing || loading}
          title="Refresh campus events from SBG portal"
          aria-label="Refresh events"
        >
          <span aria-hidden="true">🔄</span>
        </button>
      </div>

      <div className="events-search-wrapper">
        <input
          type="text"
          className="events-search-input"
          placeholder="Search fests, clubs, hackathons..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          aria-label="Search events"
        />
        {searchQuery && (
          <button
            className="events-search-clear"
            onClick={() => setSearchQuery("")}
            title="Clear search"
          >
            ×
          </button>
        )}
      </div>

      <div className="events-category-bar">
        {CATEGORIES.map((cat) => (
          <button
            key={cat}
            className={`events-cat-pill ${selectedCategory === cat ? "active" : ""}`}
            onClick={() => setSelectedCategory(cat)}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className="events-list-scroll">
        {loading ? (
          <div className="events-loading-skeleton">
            <div className="skeleton-card" />
            <div className="skeleton-card" />
            <div className="skeleton-card" />
          </div>
        ) : filteredEvents.length === 0 ? (
          <div className="events-empty-state">
            <p className="events-empty-title">No events found</p>
            <p className="events-empty-sub">
              {searchQuery ? "Try a different search term" : "Check back soon for new announcements"}
            </p>
          </div>
        ) : (
          filteredEvents.map((ev, idx) => (
            <article key={idx} className="event-card">
              <div className="event-card-top">
                <h4 className="event-card-title">{ev.title}</h4>
                {ev.category && (
                  <span className={`event-category-badge cat-${ev.category.toLowerCase().replace(/\s+/g, "-")}`}>
                    {ev.category}
                  </span>
                )}
              </div>

              {(ev.date || ev.time) && (
                <div className="event-meta-row">
                  <span className="event-meta-icon" aria-hidden="true">📆</span>
                  <span className="event-meta-text">
                    {ev.date} {ev.time ? `• ${ev.time}` : ""}
                  </span>
                </div>
              )}

              {ev.venue && (
                <div className="event-meta-row">
                  <span className="event-meta-icon" aria-hidden="true">📍</span>
                  <span className="event-meta-text">{ev.venue}</span>
                </div>
              )}

              {ev.organizer && (
                <div className="event-meta-row">
                  <span className="event-meta-icon" aria-hidden="true">🏛</span>
                  <span className="event-meta-text">{ev.organizer}</span>
                </div>
              )}

              {ev.description && (
                <p className="event-card-desc">
                  {ev.description.length > 140
                    ? `${ev.description.substring(0, 140)}...`
                    : ev.description}
                </p>
              )}

              {ev.link && (
                <div className="event-card-actions">
                  <a
                    href={ev.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="event-link-btn"
                    title="Open on SBG Portal"
                  >
                    Portal ↗
                  </a>
                </div>
              )}
            </article>
          ))
        )}
      </div>

      <div className="events-footer-note">
        <span>Powered by </span>
        <a href="https://sbg.dau.ac.in" target="_blank" rel="noopener noreferrer">
          sbg.dau.ac.in
        </a>
      </div>
    </div>
  );
}
