FROM php:8.2-apache

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN pecl install xdebug \
    && apt-get update \
    && apt-get -y --no-install-recommends install vim unzip wait-for-it libfreetype6-dev libjpeg62-turbo-dev libpng-dev libzip-dev libcurl3-dev libwebp-dev libicu-dev \
    && docker-php-ext-configure gd --with-freetype --with-jpeg --with-webp \
    && docker-php-ext-install mysqli pdo pdo_mysql pcntl gd intl zip curl \
    && docker-php-ext-enable xdebug mysqli pdo pdo_mysql pcntl gd zip intl curl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /var/www/html

RUN curl -L -o opencart.zip https://github.com/opencart/opencart/releases/download/4.1.0.3/opencart-4.1.0.3.zip && \
    unzip opencart.zip && \
    rm opencart.zip && \
    mv upload/* . && \
    chown -R www-data:www-data . && \
	chmod -R 777 .

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

RUN a2enmod rewrite

EXPOSE 80

CMD ["apache2-foreground"]