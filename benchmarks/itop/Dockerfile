FROM vbkunin/itop:3.0.0

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R www-data:www-data /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN apt-get update \
    && apt-get install -y vim php7.4-xdebug

WORKDIR /var/www/html

# Configure PHP for xdebug coverage
RUN echo "xdebug.mode=coverage" >> /etc/php/7.4/cli/conf.d/20-xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /etc/php/7.4/cli/conf.d/20-xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /etc/php/7.4/cli/conf.d/20-xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /etc/php/7.4/cli/conf.d/20-xdebug.ini

# Set proper permissions
RUN chown -R www-data:www-data /var/www/html/*.php

EXPOSE 80