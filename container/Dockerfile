# What a headless image of Pharo needs on Linux: Git's certificates, and the libraries that its user interface draws with.
# The time zones and LAPACK are for projects of the list.
FROM ubuntu:24.04
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends ca-certificates git libcairo2 libegl1 libfontconfig1 libfreetype6 \
    libgl1 libharfbuzz0b libx11-6 libxext6 libxrender1 procps fonts-dejavu-core xvfb libgl1-mesa-dri libxcursor1 libxi6 libxrandr2 libxss1 liblapack3 tzdata \
 && rm -rf /var/lib/apt/lists/*
