
/* Calculate Total Price */

function calculateTotal()
{
    var event = document.getElementById("event").value;
    var tickets = Number(document.getElementById("tickets").value);

    var price = 0;

    if(event == "music")
    {
        price = 499;
    }
    else if(event == "comedy")
    {
        price = 399;
    }
    else if(event == "food")
    {
        price = 199;
    }

    if(tickets < 1 || tickets > 10 || !Number.isInteger(tickets))
    {
        tickets = 0;
    }

    var total = price * tickets;

    document.getElementById("total").innerHTML =
        "Total Price = ₹" + total;
}


/* Submit Booking */

function submitBooking()
{
    var name = document.getElementById("name").value.trim();
    var email = document.getElementById("email").value.trim();
    var event = document.getElementById("event").value;
    var tickets = Number(document.getElementById("tickets").value);
    var date = document.getElementById("date").value;

    var payment = "";

    if(document.getElementById("upi").checked)
    {
        payment = "UPI";
    }
    else if(document.getElementById("card").checked)
    {
        payment = "Card";
    }
    else if(document.getElementById("venue").checked)
    {
        payment = "Pay at Venue";
    }


    /* Validation */

    if(name == "")
    {
        alert("Please enter your name.");
        return;
    }

    if(email == "" || !email.includes("@") || !email.includes("."))
    {
        alert("Please enter a valid email.");
        return;
    }

    if(event == "")
    {
        alert("Please select an event.");
        return;
    }

    if(document.getElementById("tickets").value == "")
    {
        alert("Please enter the number of tickets.");
        return;
    }

    if(tickets < 1 || tickets > 10 || !Number.isInteger(tickets))
    {
        alert("Please enter a whole number between 1 and 10.");
        return;
    }

    if(date == "")
    {
        alert("Please select a date.");
        return;
    }

    if(payment == "")
    {
        alert("Please select a payment method.");
        return;
    }

    if(!document.getElementById("terms").checked)
    {
        alert("Please agree to the booking terms.");
        return;
    }


    /* Calculate Price */

    var price = 0;
    var eventName = "";

    if(event == "music")
    {
        price = 499;
        eventName = "Indie Sunset Sessions";
    }
    else if(event == "comedy")
    {
        price = 399;
        eventName = "Laugh Out Loud Night";
    }
    else if(event == "food")
    {
        price = 199;
        eventName = "Street Food Festival";
    }

    var total = price * tickets;


    /* Display Booking Details */

    document.getElementById("summaryName").innerHTML = name;

    document.getElementById("summaryEvent").innerHTML = eventName;

    document.getElementById("summaryTickets").innerHTML = tickets;

    document.getElementById("summaryPayment").innerHTML = payment;

    document.getElementById("summaryTotal").innerHTML = "₹" + total;


    /* Show Confirmation */

    document.getElementById("bookingSummary").style.display = "block";

    alert("Booking submitted successfully!");
}
