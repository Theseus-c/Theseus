FROM dokuwiki/dokuwiki:2024-02-06b

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN pecl install xdebug \
    && apt-get update \
    && apt-get install -y vim\
    && docker-php-ext-enable xdebug \
    && docker-php-ext-install pcntl

WORKDIR /var/www/html

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /usr/local/etc/php/conf.d/docker-php-ext-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

EXPOSE 80
