FROM mriedmann/humhub:1.17.1

# Switch to root user to install packages
USER root

# Create coverage directory
RUN mkdir -p /var/www/html/coverage && chown -R nginx:nginx /var/www/html/coverage

# Copy coverage scripts
COPY coverage_sh/*.php /var/www/html/

# Install build dependencies, xdebug, and pcntl
RUN apk add vim \
    && apk add --no-cache php82-xdebug \
    && apk add --no-cache php82-pcntl

WORKDIR /var/www/html

# Configure PHP for xdebug coverage
RUN echo "zend_extension=xdebug" >> /etc/php82/conf.d/50_xdebug.ini \
    && echo "xdebug.mode=coverage" >> /etc/php82/conf.d/50_xdebug.ini \
    && echo "xdebug.start_with_request=yes" >> /etc/php82/conf.d/50_xdebug.ini \
    && echo "auto_prepend_file=/var/www/html/start_coverage.php" >> /etc/php82/conf.d/50_xdebug.ini \
    && echo "auto_append_file=/var/www/html/stop_coverage.php" >> /etc/php82/conf.d/50_xdebug.ini

# Set proper permissions
RUN chown -R nginx:nginx /var/www/html/*.php

EXPOSE 80