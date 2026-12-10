<?php get_header(); ?>
<main>
  <?php while ( have_posts() ) : the_post(); ?>
    <p><?php printf( esc_html__( 'Posted on %s', 'sample-theme' ), get_the_date() ); ?></p>
    <a href="<?php the_permalink(); ?>"><?php esc_html_e( 'Read more', 'sample-theme' ); ?></a>
    <span><?php printf( esc_html( _n( '%s comment', '%s comments', get_comments_number(), 'sample-theme' ) ), get_comments_number() ); ?></span>
  <?php endwhile; ?>
  <p>Sorry, no posts matched your search criteria.</p>
</main>
<?php get_footer(); ?>
