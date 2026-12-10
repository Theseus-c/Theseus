FROM php:7.4-apache

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN pecl install xdebug-3.1.6 \
    && apt-get update \
    && apt-get -y --no-install-recommends install vim unzip libzip-dev libpng-dev libicu-dev \
    && docker-php-ext-install pcntl mysqli zip gd intl \
    && docker-php-ext-enable xdebug mysqli zip gd intl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /var/www/html

RUN curl -L -o moodle.zip https://github.com/moodle/moodle/archive/refs/tags/v4.0.0.zip && \
    unzip moodle.zip && \
    rm moodle.zip && \
    mv moodle-4.0.0/* /var/www/html/ && \
    chown -R www-data:www-data . && \
	chmod -R 777 .

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

RUN chmod a+w /var/www

RUN a2enmod rewrite

EXPOSE 80

CMD ["apache2-foreground"]