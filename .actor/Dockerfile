FROM apify/actor-python:3.12

COPY requirements-actor.txt ./
RUN pip install --no-cache-dir -r requirements-actor.txt

COPY brdocs ./brdocs
COPY src ./src

RUN python3 -m compileall -q src brdocs

CMD ["python3", "-m", "src"]
