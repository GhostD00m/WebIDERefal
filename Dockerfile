FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    make \
    git \
    wget \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/bmstu-iu9/refal-5-lambda.git /opt/refal-5-lambda && \
    cd /opt/refal-5-lambda && \
    ./bootstrap.sh --no-tests

RUN apt-get update && apt-get install -y unzip wget

RUN wget http://www.botik.ru/pub/local/scp/refal5/ref5_231220.zip -O refal5_pz.zip && \
    unzip refal5_pz.zip -d /opt/refal-5-pz && \
    cd /opt/refal-5-pz/ref5_231220 && \
    make CC="gcc -w" && \
    cp refc refgo /usr/local/bin/ && \
    mkdir -p /usr/local/lib/refal5 && \
    cp *.ref *.rsl /usr/local/lib/refal5/

ENV PATH="/opt/refal-5-lambda/bin:${PATH}"
ENV RL_MODULE_PATH="/opt/refal-5-lambda/lib"

ENV REFAL5DIR="/usr/local/lib/refal5"

WORKDIR /app

CMD ["/bin/bash"]

WORKDIR /app

CMD ["/bin/bash"]