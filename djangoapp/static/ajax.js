
document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("eventSearch");
    const resultsContainer = document.getElementById("eventResults");
    const searchStatus = document.getElementById("searchStatus");

    if (!searchInput || !resultsContainer) return;

    let timeout = null;

    searchInput.addEventListener("input", function () {
        clearTimeout(timeout);

        timeout = setTimeout(() => {
            const query = searchInput.value.trim();

            fetch(`/ajax/event-search/?q=${encodeURIComponent(query)}`)
                .then(response => response.json())
                .then(data => {
                    resultsContainer.innerHTML = "";

                    if (data.events.length === 0) {
                        resultsContainer.innerHTML =
                            "<p>No events found.</p>";

                        if (searchStatus) {
                            searchStatus.textContent = "No matching events.";
                        }
                        return;
                    }

                    data.events.forEach(event => {

                        // IMAGE
                        const eventImage = event.image_url
                            ? `<img src="${event.image_url}" alt="${event.event_name}">`
                            : `<div class="no-image">Image unavailable</div>`;

                        // SOLD OUT BADGE
                        const soldOutBadge = event.sold_out
                            ? `<span class="event-badge" style="background-color:#dc3545;">
                                    SOLD OUT
                               </span>`
                            : `<span class="event-badge">
                                    ${event.category.toUpperCase()}
                               </span>`;

                        // BOOKING BUTTON
                        const bookingButton = event.sold_out
                            ? `<button class="button" disabled
                                    style="background-color:gray;cursor:not-allowed;">
                                    Sold Out
                               </button>`
                            : `<a href="/bookings/?event=${event.id}"
                                    class="button">
                                    Book Now
                               </a>`;

                        resultsContainer.innerHTML += `
                            <article class="event-card">
                                <div class="event-image">
                                    ${eventImage}
                                    ${soldOutBadge}
                                </div>

                                <div class="event-details">
                                    <p class="event-date">${event.schedule}</p>
                                    <h3>${event.event_name}</h3>
                                    <p>${event.description}</p>
                                    <p class="event-location">
                                        📍 ${event.location}
                                    </p>

                                    <div class="event-bottom">
                                        <span class="event-price">
                                            ₹${event.ticket_price}
                                            <small>/ person</small>
                                        </span>

                                        ${bookingButton}
                                    </div>
                                </div>
                            </article>
                        `;
                    });

                    if (searchStatus) {
                        searchStatus.textContent =
                            `${data.events.length} event(s) found.`;
                    }
                })
                .catch(error => {
                    console.error("Search error:", error);

                    if (searchStatus) {
                        searchStatus.textContent =
                            "Something went wrong. Please try again.";
                    }
                });
        }, 300);
    });
});
