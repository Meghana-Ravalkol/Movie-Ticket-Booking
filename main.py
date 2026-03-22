from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional

app = FastAPI()

movies = [
    {"id":1,"title":"Atonement","genre":"Drama","language":"English","duration_mins":123,"ticket_price":220,"seats_available":50},
    {"id":2,"title":"The Great Gatsby","genre":"Drama","language":"English","duration_mins":143,"ticket_price":250,"seats_available":40},
    {"id":3,"title":"Varun Doctor","genre":"Comedy","language":"Tamil","duration_mins":150,"ticket_price":180,"seats_available":60},
    {"id":4,"title":"Mahanati","genre":"Drama","language":"Telugu","duration_mins":177,"ticket_price":200,"seats_available":30},
    {"id":5,"title":"Shyam Singha Roy","genre":"Drama","language":"Telugu","duration_mins":157,"ticket_price":230,"seats_available":20},
    {"id":6,"title":"Interstellar","genre":"Action","language":"English","duration_mins":169,"ticket_price":300,"seats_available":70}
]

bookings = []
booking_counter = 1
holds = []
hold_counter = 1

# ------------------ MODELS ------------------
class BookingRequest(BaseModel):
    customer_name: str = Field(min_length=2)
    movie_id: int = Field(gt=0)
    seats: int = Field(gt=0, le=10)
    phone: str = Field(min_length=10)
    seat_type: str = "standard"
    promo_code: str = ""

class NewMovie(BaseModel):
    title: str = Field(min_length=2)
    genre: str = Field(min_length=2)
    language: str = Field(min_length=2)
    duration_mins: int = Field(gt=0)
    ticket_price: int = Field(gt=0)
    seats_available: int = Field(gt=0)

class HoldRequest(BaseModel):
    customer_name: str
    movie_id: int
    seats: int

# ------------------ HELPERS ------------------
def find_movie(movie_id):
    return next((m for m in movies if m["id"] == movie_id), None)

def calculate_ticket_cost(price, seats, seat_type, promo):
    multiplier = 1
    if seat_type == "premium":
        multiplier = 1.5
    elif seat_type == "recliner":
        multiplier = 2

    original = price * seats * multiplier

    discount = 0
    if promo == "SAVE10":
        discount = 0.1
    elif promo == "SAVE20":
        discount = 0.2

    final = original * (1 - discount)
    return original, final

# ------------------ DAY 1 ------------------
@app.get("/")
def home():
    return {"message": "Welcome to CineStar Booking"}

@app.get("/movies")
def get_movies():
    total_seats = sum(m["seats_available"] for m in movies)
    return {"movies": movies, "total": len(movies), "total_seats_available": total_seats}

@app.get("/movies/summary")
def summary():
    prices = [m["ticket_price"] for m in movies]
    genre_count = {}
    for m in movies:
        genre_count[m["genre"]] = genre_count.get(m["genre"],0)+1

    return {
        "total_movies": len(movies),
        "most_expensive": max(prices),
        "cheapest": min(prices),
        "total_seats": sum(m["seats_available"] for m in movies),
        "genre_count": genre_count
    }

@app.get("/movies/filter")
def filter_movies(
    genre: Optional[str]=None,
    language: Optional[str]=None,
    max_price: Optional[int]=None,
    min_seats: Optional[int]=None
):
    return filter_movies_logic(genre, language, max_price, min_seats)

@app.get("/bookings")
def get_bookings():
    revenue = sum(b["final_cost"] for b in bookings)
    return {"bookings": bookings, "total": len(bookings), "total_revenue": revenue}

# ------------------ FILTER ------------------
def filter_movies_logic(genre, language, max_price, min_seats):
    result = movies
    if genre is not None:
        result = [m for m in result if m["genre"].lower()==genre.lower()]
    if language is not None:
        result = [m for m in result if m["language"].lower()==language.lower()]
    if max_price is not None:
        result = [m for m in result if m["ticket_price"]<=max_price]
    if min_seats is not None:
        result = [m for m in result if m["seats_available"]>=min_seats]
    return result

# ------------------ CRUD ------------------
@app.post("/movies", status_code=201)
def add_movie(movie: NewMovie):
    if any(m["title"].lower()==movie.title.lower() for m in movies):
        raise HTTPException(400,"Duplicate movie")
    new = movie.dict()
    new["id"] = len(movies)+1
    movies.append(new)
    return new

@app.put("/movies/{movie_id}")
def update_movie(movie_id:int, ticket_price: Optional[int]=None, seats_available: Optional[int]=None):
    m = find_movie(movie_id)
    if not m:
        raise HTTPException(404,"Movie not found")
    if ticket_price is not None:
        m["ticket_price"]=ticket_price
    if seats_available is not None:
        m["seats_available"]=seats_available
    return m

@app.delete("/movies/{movie_id}")
def delete_movie(movie_id:int):
    m = find_movie(movie_id)
    if not m:
        raise HTTPException(404,"Movie not found")
    if any(b["movie_id"]==movie_id for b in bookings):
        raise HTTPException(400,"Cannot delete, bookings exist")
    movies.remove(m)
    return {"message":"Deleted"}

# ------------------ BOOKING ------------------
@app.post("/bookings", status_code=201)
def book_ticket(req: BookingRequest):
    global booking_counter
    m = find_movie(req.movie_id)
    if not m:
        raise HTTPException(404,"Movie not found")

    if req.seats > m["seats_available"]:
        raise HTTPException(400,"Not enough seats")

    original, final = calculate_ticket_cost(m["ticket_price"], req.seats, req.seat_type, req.promo_code)
    m["seats_available"] -= req.seats

    booking = {
        "booking_id": booking_counter,
        "customer_name": req.customer_name,
        "movie_id": req.movie_id,
        "movie_title": m["title"],
        "seats": req.seats,
        "seat_type": req.seat_type,
        "original_cost": original,
        "final_cost": final
    }
    booking_counter += 1
    bookings.append(booking)
    return booking

# ------------------ HOLDS ------------------
@app.post("/seat-hold")
def hold_seat(req: HoldRequest):
    global hold_counter
    m = find_movie(req.movie_id)
    if not m or req.seats > m["seats_available"]:
        raise HTTPException(400,"Cannot hold")

    m["seats_available"] -= req.seats

    hold = {"hold_id": hold_counter, **req.dict()}
    hold_counter += 1
    holds.append(hold)
    return hold

@app.get("/seat-hold")
def get_holds():
    return holds

@app.post("/seat-confirm/{hold_id}")
def confirm_hold(hold_id:int):
    global booking_counter
    hold = next((h for h in holds if h["hold_id"]==hold_id), None)
    if not hold:
        raise HTTPException(404,"Hold not found")

    m = find_movie(hold["movie_id"])
    booking = {
        "booking_id": booking_counter,
        "customer_name": hold["customer_name"],
        "movie_id": hold["movie_id"],
        "movie_title": m["title"],
        "seats": hold["seats"],
        "final_cost": m["ticket_price"] * hold["seats"]
    }

    booking_counter += 1
    bookings.append(booking)
    holds.remove(hold)
    return booking

@app.delete("/seat-release/{hold_id}")
def release_hold(hold_id:int):
    hold = next((h for h in holds if h["hold_id"]==hold_id), None)
    if not hold:
        raise HTTPException(404,"Hold not found")

    m = find_movie(hold["movie_id"])
    m["seats_available"] += hold["seats"]
    holds.remove(hold)
    return {"message":"Released"}

# ------------------ SEARCH ------------------
@app.get("/movies/search")
def search_movies(keyword:str):
    res = [m for m in movies if keyword.lower() in m["title"].lower()
           or keyword.lower() in m["genre"].lower()
           or keyword.lower() in m["language"].lower()]
    return {"total_found": len(res), "data": res} if res else {"message":"No results"}

# ------------------ SORT ------------------
@app.get("/movies/sort")
def sort_movies(sort_by:str="ticket_price", order:str="asc"):
    if sort_by not in ["ticket_price","title","duration_mins","seats_available"]:
        raise HTTPException(400,"Invalid sort")
    return sorted(movies, key=lambda x:x[sort_by], reverse=(order=="desc"))

# ------------------ PAGINATION ------------------
@app.get("/movies/page")
def paginate(page:int=1, limit:int=3):
    total=len(movies)
    start=(page-1)*limit
    end=start+limit
    return {"total_pages": (total+limit-1)//limit, "data": movies[start:end]}

# ------------------ BOOKINGS ADV ------------------
@app.get("/bookings/search")
def search_booking(name:str):
    return [b for b in bookings if name.lower() in b["customer_name"].lower()]

@app.get("/bookings/sort")
def sort_booking(sort_by:str="final_cost"):
    return sorted(bookings, key=lambda x:x[sort_by])

@app.get("/bookings/page")
def page_booking(page:int=1, limit:int=3):
    total=len(bookings)
    start=(page-1)*limit
    end=start+limit
    return {"total_pages": (total+limit-1)//limit, "data": bookings[start:end]}

# ------------------ BROWSE ------------------
@app.get("/movies/browse")
def browse(keyword:Optional[str]=None, genre:Optional[str]=None, language:Optional[str]=None,
           sort_by:str="ticket_price", order:str="asc", page:int=1, limit:int=3):

    result=movies

    if keyword:
        result=[m for m in result if keyword.lower() in m["title"].lower()]

    if genre:
        result=[m for m in result if m["genre"].lower()==genre.lower()]

    if language:
        result=[m for m in result if m["language"].lower()==language.lower()]

    result=sorted(result, key=lambda x:x[sort_by], reverse=(order=="desc"))

    start=(page-1)*limit
    end=start+limit

    return {"total_pages": (len(result)+limit-1)//limit, "data": result[start:end]}


@app.get("/movies/{movie_id}")
def get_movie(movie_id: int):
    m = find_movie(movie_id)
    if not m:
        raise HTTPException(404, "Movie not found")
    return m
