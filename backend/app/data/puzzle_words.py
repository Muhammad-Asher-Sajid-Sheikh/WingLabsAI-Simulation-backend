"""Daily Puzzle word bank. One word per day, 4 clues from vague to obvious.

Rules (checked by tests): answer is A-Z only, 5 to 9 letters, exactly 4 clues, and no clue contains the answer.
To add a word, append an entry. Do not reorder or delete words that were already used, or the daily order changes.
"""

CLUES_PER_WORD = 4

WORDS: list[dict] = [
    # ---------- Programming ----------
    {"answer": "RECURSION", "category": "Programming", "clues": [
        "Something defined in terms of itself.",
        "It needs a base case, or it never stops.",
        "Factorial and Fibonacci are classic examples.",
        "A function that calls itself."]},
    {"answer": "VARIABLE", "category": "Programming", "clues": [
        "A named place where a program keeps a value.",
        "Its value can change while the program runs.",
        "In x = 5, the letter x is one.",
        "You declare it, then assign it data."]},
    {"answer": "FUNCTION", "category": "Programming", "clues": [
        "A reusable block of code with a name.",
        "You call it, give it inputs and often get a result back.",
        "def and return are used to make one in Python.",
        "Also called a method when it belongs to a class."]},
    {"answer": "ALGORITHM", "category": "Programming", "clues": [
        "A step-by-step method for solving a problem.",
        "Sorting and searching are famous types.",
        "Its speed is measured with Big O notation.",
        "A recipe for a computer."]},
    {"answer": "COMPILER", "category": "Programming", "clues": [
        "A tool that translates code before it runs.",
        "It turns source code into machine code.",
        "GCC is a famous one for C.",
        "It reports syntax errors before the program starts."]},
    {"answer": "DATABASE", "category": "Programming", "clues": [
        "An organised collection of stored data.",
        "SQL is used to talk to many of them.",
        "PostgreSQL and MongoDB are examples.",
        "Tables, rows and columns live inside it."]},
    {"answer": "POINTER", "category": "Programming", "clues": [
        "It does not hold a value, it holds an address.",
        "Common in C and C++.",
        "Dereferencing it gives you the value at that address.",
        "A null one refers to nothing."]},
    {"answer": "BOOLEAN", "category": "Programming", "clues": [
        "A type with only two possible values.",
        "Named after the mathematician George Boole.",
        "True or false.",
        "The result of every comparison like 5 > 3."]},
    {"answer": "ITERATION", "category": "Programming", "clues": [
        "Doing something again and again.",
        "A for loop does it.",
        "Each repeat of a loop body is one of these.",
        "A loop-based alternative to recursion."]},
    {"answer": "DEBUGGING", "category": "Programming", "clues": [
        "Hunting down mistakes in a program.",
        "Breakpoints and print statements help.",
        "A famous story says it began with a moth in a computer.",
        "Finding and fixing bugs."]},
    {"answer": "FRAMEWORK", "category": "Programming", "clues": [
        "A ready-made structure to build software on.",
        "React and Django are examples.",
        "It calls your code, rather than you calling it.",
        "More than a library: it sets the overall structure."]},
    {"answer": "INTERFACE", "category": "Programming", "clues": [
        "A shared boundary where two things meet.",
        "In code it lists methods without writing their bodies.",
        "A class can implement one.",
        "The GUI is the user kind."]},
    {"answer": "SYNTAX", "category": "Programming", "clues": [
        "The grammar rules of a programming language.",
        "Break them and the code will not run.",
        "A missing bracket causes an error about it.",
        "Highlighted by your code editor."]},
    {"answer": "QUEUE", "category": "Programming", "clues": [
        "First in, first out.",
        "People waiting at a counter form one.",
        "Items are added at the back and removed from the front.",
        "The opposite of a stack's last-in-first-out."]},
    {"answer": "STACK", "category": "Programming", "clues": [
        "Last in, first out.",
        "Think of a pile of plates.",
        "Push and pop are its main actions.",
        "Function calls are tracked on the call kind."]},
    # ---------- Aviation and physics ----------
    {"answer": "AILERON", "category": "Aviation", "clues": [
        "A movable surface on the back edge of a wing.",
        "Pilots use it to roll the plane.",
        "It moves up on one wing and down on the other.",
        "Controls banking left or right."]},
    {"answer": "RUDDER", "category": "Aviation", "clues": [
        "A control surface on the tail fin.",
        "It swings the nose left or right.",
        "Pilots work it with foot pedals.",
        "Steers the plane in yaw, like on a boat."]},
    {"answer": "ELEVATOR", "category": "Aviation", "clues": [
        "A movable surface on the horizontal tail.",
        "It tilts the nose up or down.",
        "Pulling back on the control column raises it.",
        "Controls pitch."]},
    {"answer": "THROTTLE", "category": "Aviation", "clues": [
        "A lever that controls engine power.",
        "Pushing it forward gives more speed.",
        "Pilots set it high for take-off.",
        "Opening it lets more fuel and air in."]},
    {"answer": "ALTITUDE", "category": "Aviation", "clues": [
        "How high you are above a reference level.",
        "An altimeter shows it.",
        "It is usually measured above sea level.",
        "Higher means thinner air."]},
    {"answer": "LANDING", "category": "Aviation", "clues": [
        "The final stage of a flight.",
        "The wheels touch the ground.",
        "It needs slowing down and flaring before touchdown.",
        "The opposite of take-off."]},
    {"answer": "RUNWAY", "category": "Aviation", "clues": [
        "A long strip prepared for aircraft.",
        "Planes accelerate along it before lifting off.",
        "Numbers painted on it show its compass direction.",
        "Where take-offs and landings happen."]},
    {"answer": "COCKPIT", "category": "Aviation", "clues": [
        "The place where the pilots sit.",
        "Full of dials, screens and switches.",
        "Also called the flight deck.",
        "Found at the front of the aircraft."]},
    {"answer": "FUSELAGE", "category": "Aviation", "clues": [
        "The main body of an aeroplane.",
        "The wings and tail attach to it.",
        "Passengers and cargo travel inside it.",
        "A long tube, usually made of metal or composites."]},
    {"answer": "PROPELLER", "category": "Aviation", "clues": [
        "Spinning blades that pull an aircraft forward.",
        "Each blade is a small rotating wing.",
        "Turned by a piston or turbine engine.",
        "Found on the nose of many small planes."]},
    {"answer": "GLIDER", "category": "Aviation", "clues": [
        "An aircraft with no engine.",
        "It stays up by finding rising air.",
        "Pilots look for thermals.",
        "Soars like a bird."]},
    {"answer": "THRUST", "category": "Aviation", "clues": [
        "The forward force of an aircraft.",
        "Produced by engines or propellers.",
        "It must beat drag to speed up.",
        "One of the four main forces of flight."]},
    {"answer": "AIRFOIL", "category": "Aviation", "clues": [
        "The cross-section shape of a wing.",
        "Curved on top and flatter below.",
        "Air flowing over it creates lift.",
        "Also used for propeller blades."]},
    {"answer": "ALTIMETER", "category": "Aviation", "clues": [
        "An instrument in the cockpit.",
        "It measures air pressure to show height.",
        "It needs the local pressure set correctly.",
        "Tells pilots how high they are."]},
    {"answer": "PARACHUTE", "category": "Aviation", "clues": [
        "A canopy that slows a fall.",
        "It works by creating drag.",
        "Pulled open with a ripcord.",
        "Skydivers wear it on their back."]},
    {"answer": "GRAVITY", "category": "Physics", "clues": [
        "The force pulling everything toward Earth.",
        "It gives objects their weight.",
        "Newton is said to have wondered about it under an apple tree.",
        "Roughly 9.8 metres per second squared at the surface."]},
    {"answer": "VELOCITY", "category": "Physics", "clues": [
        "Speed with a direction.",
        "Measured in metres per second.",
        "A vector quantity.",
        "How fast something moves, and which way."]},
    {"answer": "FRICTION", "category": "Physics", "clues": [
        "A force that resists sliding.",
        "Rubbing your hands together makes heat because of it.",
        "Brakes use it to stop wheels.",
        "Rough surfaces have more of it."]},
    {"answer": "MOMENTUM", "category": "Physics", "clues": [
        "Mass multiplied by velocity.",
        "A heavy plane moving fast has a lot of it.",
        "It is conserved in collisions.",
        "Hard to stop when there is plenty."]},
]
