"""Reviewed multiple choice items. The first choice is the key before shuffling."""
from random import SystemRandom
from uuid import uuid4

rng = SystemRandom()
BANK = {
"Mathematics": """Fractions|Which fraction equals 0.75?|3/4|2/3|4/5|1/4
Geometry|A triangle has angles 35° and 65°. Find the third.|80°|90°|100°|70°
Algebra|Solve 4x + 3 = 27.|6|5|7|8
Ratios|Red and blue beads are in a 2:3 ratio. Of 25 beads, how many are blue?|15|10|12|20
Patterns|Continue the pattern of square numbers: 1, 4, 9, 16, …|25|20|24|36
Probability|A bag has 2 red and 6 blue balls. Chance of drawing red at random?|1/4|1/3|1/2|3/4
Averages|The mean of 6, 8 and x is 9. Find x.|13|10|11|12
Area|A rectangle measures 7 cm by 4 cm. What is its area?|28 cm²|22 cm²|11 cm²|14 cm²
Percentages|A book costs 240 before a 15% discount. What is the new price?|204|225|216|200
Rates|A train travels 150 km in 2.5 hours. Find its average speed.|60 km/h|75 km/h|50 km/h|65 km/h
Integers|Which number is closest to zero?|-2|3|-5|4
Exponents|What is 2³ × 2²?|32|64|16|12
Units|How many millilitres are in 1.25 litres?|1250|125|1025|1205
Logic|Which number is divisible by both 4 and 6?|36|18|28|42
Perimeter|A square has area 49 m². Find its perimeter.|28 m|14 m|21 m|56 m""",
"Science": """Plants|Which gas do plants absorb for photosynthesis?|Carbon dioxide|Oxygen|Hydrogen|Helium
Motion|A moving bicycle slows when the brakes grip. Which force acts there?|Friction|Gravity alone|Magnetism|Buoyancy
Cells|Which structure contains most DNA in an animal cell?|Nucleus|Ribosome|Cell membrane|Vacuole
Heat|Why does a metal spoon warm up in soup?|Conduction|Evaporation|Reflection|Condensation
Chemistry|Which change forms a new substance?|Iron rusts|Ice melts|Salt dissolves in water|Glass breaks
Light|A straw looks bent in water. What explains this?|Refraction|Evaporation|Absorption alone|Magnetism
Electricity|What happens if a wire breaks in a simple series circuit?|The bulb goes out|The bulb gets brighter|Current doubles|Voltage doubles
Ecology|Which organism is a producer?|Grass|Rabbit|Hawk|Fox
Experiment|To test how light affects plants, what should you deliberately vary?|Light exposure|Plant species|Soil type|Pot size
Astronomy|What causes day and night on Earth?|Earth rotates|Moon rotates|Earth orbits the Sun|Clouds move
Water|Droplets form on the outside of a cold glass. What happened?|Condensation|Boiling|Melting|Sublimation
Sound|What happens to pitch when frequency increases?|It rises|It falls|It stays fixed|It becomes silent
Density|A solid block floats in water. Its average density is generally…|Less than water|Greater than water|Always zero|Infinite
Body|Which organ pumps blood around the body?|Heart|Liver|Kidney|Lung
Energy|A falling ball speeds up. Which energy increases?|Kinetic|Gravitational potential|Chemical|Nuclear""",
"English": """Grammar|Choose the verb: Each of the books ___ a label.|has|have|are|were
Vocabulary|Which word is closest to reluctant?|Unwilling|Eager|Cheerful|Hasty
Inference|Mira folded her wet umbrella at the door. What most likely happened?|It rained|She cooked|She slept|It was snowing indoors
Punctuation|Choose the correct possessive for the bicycle of one girl.|The girl's bicycle|The girls bicycle|The girls' bicycle|The girl bicycle
Tense|Complete: By the time we arrived, the train ___.|had left|will leave|is leaving|leaves
Writing|Which sentence uses the active voice?|Ravi drew a map.|A map was drawn.|The map was drawn by Ravi.|A map is being drawn.
Imagery|Which phrase is a simile?|As light as a feather|Time is money|The wind whispered|A sea of people
Spelling|Choose the correctly spelled word.|Necessary|Neccessary|Necesary|Necessery
Pronouns|Complete: She gave the notes to Arun and ___.|me|I|my|mine
Connectors|Choose the contrast: It was cold, ___ we went swimming.|but|because|so that|since
Adverbs|Identify the adverb: The quiet dog moved slowly.|slowly|quiet|dog|moved
Prefixes|Which prefix makes possible negative?|im-|in-|un-|dis-
Reading|A text lists steps to bake bread. What is its main purpose?|To instruct|To entertain|To argue|To describe a person
Articles|Complete: She waited for ___ hour.|an|a|many|some
Antonyms|Choose the opposite of expand.|Shrink|Grow|Extend|Widen""",
"Computer Science": """Algorithms|Which approach repeatedly halves a sorted search interval?|Binary search|Linear search|Bubble sort|Random search
Python|What does len([2, 4, 6]) return?|3|6|12|2
Logic|What is True AND False?|False|True|1|None
Data|Which structure removes the most recently added item first?|Stack|Queue|Set|Graph
Loops|How many times does Python run for i in range(2, 7)?|5|7|6|4
Binary|What is binary 101 in decimal?|5|3|6|7
Hardware|Which memory usually loses its contents when power is off?|RAM|SSD|ROM|Flash drive
Networks|What does DNS normally translate a domain name into?|IP address|File size|Password|Pixel colour
Debugging|What is the last valid index of a Python list with 5 items?|4|5|6|1
Databases|Which SQL keyword retrieves rows?|SELECT|INSERT|DELETE|UPDATE
Functions|What does a return statement do in Python?|Gives a result to the caller and exits|Always prints|Repeats a loop|Imports a module
Variables|x = 3, then x = x * 2. What is x?|6|3|5|9
Sorting|Which list is sorted in ascending order?|1, 4, 7|7, 4, 1|4, 1, 7|7, 1, 4
Web|Which language primarily styles web pages?|CSS|HTML|SQL|CSV
Abstraction|Why split a long program into functions?|Reuse and test smaller parts|Remove all inputs|Guarantee no bugs|Prevent all changes""",
"Social Studies": """Geography|Which imaginary line divides Earth into northern and southern hemispheres?|Equator|Prime meridian|Tropic of Cancer|Arctic Circle
Maps|On a map 1 cm represents 5 km. How far is 4 cm?|20 km|9 km|15 km|25 km
History|Which is a primary source for an event?|An eyewitness diary|A modern textbook|A review of a textbook|A later summary
Civics|What is the purpose of a secret ballot?|Protect the voter's choice|Publish every vote by name|Stop all counting|Choose candidates by age
Economics|A family buys a book instead of a movie ticket. What is the opportunity cost?|The forgone movie|The book cover|All future earnings|The shop's rent
Climate|Which describes climate?|Long-term rainfall patterns|Today's rain|This morning's fog|A single storm
Resources|Which energy source is renewable?|Wind|Coal|Petroleum|Natural gas
Directions|Facing east, turn left. Which way are you facing?|North|South|West|East
Trade|Goods bought from another country are called what?|Imports|Exports|Taxes|Savings
Chronology|Which year came first?|300 BCE|100 BCE|100 CE|300 CE
Landforms|A river deposits sediment near its mouth. What may form?|Delta|Glacier|Volcano|Plateau
Government|Which branch generally interprets laws in court?|Judiciary|Legislature|Cabinet|Civil service
Population|200 residents live on 4 km². What is the population density?|50 per km²|800 per km²|25 per km²|100 per km²
Conservation|Which action reduces soil erosion on slopes?|Terracing|Clearing trees|Overgrazing|Removing roots
Transport|Why have many cities developed near navigable rivers?|Access to water and trade|Permanent protection from floods|No need for roads|No seasonal changes"""
}
SUBJECTS = ["Mixed",*BANK]


def draw(subject, previous):
    if subject not in SUBJECTS:
        raise ValueError("Choose a listed discovery subject.")
    papers = []
    for area,bank in BANK.items():
        if subject not in ("Mixed",area):
            continue
        available = [line.split("|") for line in bank.splitlines() if line.split("|")[1] not in previous]
        for topic,prompt,*options in rng.sample(available,1 if subject=="Mixed" else 5):
            correct = options[0]
            rng.shuffle(options)
            papers.append(dict(question_id=uuid4().hex, question=prompt, dimension=topic,
                area=area,difficulty="standard",correct=correct,
                options=[dict(id=key,text=value) for key,value in zip("ABCD",options)]))
    rng.shuffle(papers)
    return papers

