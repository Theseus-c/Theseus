FROM docker.io/martialblog/limesurvey:5-apache

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN pecl install xdebug \
    && apt-get update \
    && apt-get -y --no-install-recommends install vim unzip netcat zlib1g-dev libpng-dev libwebp-dev libjpeg-dev libfreetype-dev libicu-dev libzip-dev libcurl4-openssl-dev libssl-dev curl \
    && docker-php-ext-configure gd --with-freetype --with-jpeg --with-webp \
    && docker-php-ext-install mysqli pdo pdo_mysql pcntl gd intl zip curl \
    && docker-php-ext-enable xdebug mysqli pdo pdo_mysql pcntl gd zip intl curl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /var/www/html

RUN curl -L -o limesurvey.zip https://github.com/LimeSurvey/LimeSurvey/archive/refs/tags/5.6.4+230206.zip && \
    unzip limesurvey.zip && \
    rm limesurvey.zip && \
    cp -r LimeSurvey-5.6.4-230206/* . && \
    rm -rf LimeSurvey-5.6.4-230206 && \
    chown -R www-data:www-data . && \
	chmod -R 777 .

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

RUN mkdir -p /var/www/html/tmp/runtime \
    && mkdir -p /var/www/html/upload/surveys \
    && chown -R www-data:www-data /var/www/html/tmp \
    && chown -R www-data:www-data /var/www/html/upload

RUN a2enmod rewrite

EXPOSE 8080

CMD ["apache2-foreground"]